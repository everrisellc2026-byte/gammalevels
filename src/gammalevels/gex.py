"""Gamma exposure (GEX) calculations from an options chain.

Convention (the common "dealer" approximation): dealers are assumed long the
calls and short the puts that customers hold, so call gamma counts positive
and put gamma counts negative. GEX is reported in dollars of delta change per
1% move in the underlying:

    GEX = gamma * open_interest * contract_multiplier * spot**2 * 0.01

This is a model, not a measurement of real dealer positioning.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .greeks import bs_gamma

REQUIRED_COLUMNS = {"strike", "type", "open_interest", "iv", "expiry"}
MIN_T_YEARS = 1.0 / (365 * 24)  # floor of one hour, so 0DTE stays finite


@dataclass
class GexLevels:
    spot: float
    net_gex: float
    call_wall: float | None
    put_wall: float | None
    zero_gamma: float | None
    regime: str
    top_strikes: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _normalise_chain(chain: pd.DataFrame) -> pd.DataFrame:
    df = chain.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    missing = REQUIRED_COLUMNS - set(df.columns)
    if missing:
        raise ValueError(f"chain is missing columns: {sorted(missing)}")
    df["type"] = df["type"].astype(str).str.strip().str.upper().str[0]
    bad = ~df["type"].isin(["C", "P"])
    if bad.any():
        raise ValueError("column 'type' must be C/P or call/put")
    df["expiry"] = pd.to_datetime(df["expiry"])
    for col in ("strike", "open_interest", "iv"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["strike", "open_interest", "iv"])
    # Accept IV given in percent (e.g. 18.5) as well as decimals (0.185)
    if df["iv"].median() > 3:
        df["iv"] = df["iv"] / 100.0
    return df


def _seconds_to_expiry(expiry: pd.Series, asof=None) -> np.ndarray:
    if asof is None:
        asof = datetime.now(timezone.utc)
    asof_ts = pd.Timestamp(asof)
    if asof_ts.tzinfo is None:
        asof_ts = asof_ts.tz_localize("UTC")
    exp = pd.to_datetime(expiry).dt.normalize() + pd.Timedelta(hours=16)
    exp = exp.dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    return (exp - asof_ts).dt.total_seconds().to_numpy()


def time_to_expiry(expiry: pd.Series, asof=None) -> np.ndarray:
    """Years from `asof` to 16:00 US/Eastern on each expiry date (floored at one hour)."""
    return np.maximum(_seconds_to_expiry(expiry, asof) / (365.0 * 24 * 3600), MIN_T_YEARS)


def gex_by_strike(chain, spot, asof=None, rate=0.0, div_yield=0.0, multiplier=100):
    """Return a DataFrame indexed by strike with call_gex, put_gex, net_gex."""
    df = _normalise_chain(chain)
    df = df[_seconds_to_expiry(df["expiry"], asof) > 0]  # drop expired contracts
    if df.empty:
        raise ValueError("no unexpired contracts in the chain")
    t = time_to_expiry(df["expiry"], asof)
    gamma = bs_gamma(spot, df["strike"].to_numpy(), df["iv"].to_numpy(), t, rate, div_yield)
    sign = np.where(df["type"].to_numpy() == "C", 1.0, -1.0)
    df = df.assign(gex=sign * gamma * df["open_interest"].to_numpy() * multiplier * spot**2 * 0.01)
    out = df.pivot_table(index="strike", columns="type", values="gex", aggfunc="sum", fill_value=0.0)
    out = out.reindex(columns=["C", "P"], fill_value=0.0)
    out.columns = ["call_gex", "put_gex"]
    out["net_gex"] = out["call_gex"] + out["put_gex"]
    return out.sort_index()


def total_gex_at(chain, spot, asof=None, rate=0.0, div_yield=0.0, multiplier=100) -> float:
    return float(gex_by_strike(chain, spot, asof, rate, div_yield, multiplier)["net_gex"].sum())


def gex_profile(chain, spot, asof=None, rate=0.0, div_yield=0.0, multiplier=100,
                pct_range=0.10, steps=201) -> pd.DataFrame:
    """Total net GEX recomputed at hypothetical spot prices around `spot`."""
    df = _normalise_chain(chain)
    df = df[_seconds_to_expiry(df["expiry"], asof) > 0]
    prices = np.linspace(spot * (1 - pct_range), spot * (1 + pct_range), steps)
    t = time_to_expiry(df["expiry"], asof)
    sign = np.where(df["type"].to_numpy() == "C", 1.0, -1.0)
    oi = df["open_interest"].to_numpy()
    # gamma for every (price, contract) pair in one vectorised call
    gamma = bs_gamma(prices[:, None], df["strike"].to_numpy()[None, :],
                     df["iv"].to_numpy()[None, :], t[None, :], rate, div_yield)
    totals = (gamma * sign * oi).sum(axis=1) * multiplier * prices**2 * 0.01
    return pd.DataFrame({"price": prices, "net_gex": totals})


def zero_gamma_level(profile: pd.DataFrame, spot: float) -> float | None:
    """Price where the net GEX profile crosses zero, choosing the crossing nearest spot."""
    p = profile["price"].to_numpy()
    g = profile["net_gex"].to_numpy()
    crossings = []
    for i in range(len(g) - 1):
        if g[i] == 0:
            crossings.append(p[i])
        elif g[i] * g[i + 1] < 0:
            crossings.append(p[i] - g[i] * (p[i + 1] - p[i]) / (g[i + 1] - g[i]))
    if not crossings:
        return None
    return float(min(crossings, key=lambda x: abs(x - spot)))


def compute_levels(chain, spot, asof=None, rate=0.0, div_yield=0.0, multiplier=100,
                   top_n=5, pct_range=0.10) -> GexLevels:
    """Key GEX levels: call wall, put wall, zero-gamma flip, net GEX, top strikes."""
    by_strike = gex_by_strike(chain, spot, asof, rate, div_yield, multiplier)
    net = float(by_strike["net_gex"].sum())
    call_wall = float(by_strike["call_gex"].idxmax()) if (by_strike["call_gex"] > 0).any() else None
    put_wall = float(by_strike["put_gex"].idxmin()) if (by_strike["put_gex"] < 0).any() else None
    profile = gex_profile(chain, spot, asof, rate, div_yield, multiplier, pct_range)
    flip = zero_gamma_level(profile, spot)
    top = by_strike.reindex(by_strike["net_gex"].abs().sort_values(ascending=False).index).head(top_n)
    top_strikes = [{"strike": float(k), "net_gex": float(v)} for k, v in top["net_gex"].items()]
    regime = "positive gamma" if net >= 0 else "negative gamma"
    return GexLevels(spot=float(spot), net_gex=net, call_wall=call_wall, put_wall=put_wall,
                     zero_gamma=flip, regime=regime, top_strikes=top_strikes)
