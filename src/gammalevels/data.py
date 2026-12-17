"""Loading options chains."""

from __future__ import annotations

import pandas as pd


def load_csv(path) -> pd.DataFrame:
    """Read a chain CSV with columns: strike, type (C/P), open_interest, iv, expiry."""
    return pd.read_csv(path)


def fetch_yfinance(symbol: str, max_expiries: int = 4):
    """Fetch a chain from Yahoo Finance via the optional `yfinance` package.

    Returns (chain DataFrame, spot price). Yahoo data is delayed and its open
    interest updates once a day; check the provider's terms before relying on it.
    Index symbols use a caret on Yahoo, e.g. "^SPX".
    """
    try:
        import yfinance as yf
    except ImportError as exc:  # pragma: no cover
        raise ImportError("install the extra: pip install 'gammalevels[yahoo]'") from exc

    tk = yf.Ticker(symbol)
    hist = tk.history(period="5d")
    if hist.empty:
        raise ValueError(f"no price data for {symbol}")
    spot = float(hist["Close"].iloc[-1])
    frames = []
    for exp in list(tk.options)[:max_expiries]:
        oc = tk.option_chain(exp)
        for side, kind in ((oc.calls, "C"), (oc.puts, "P")):
            frames.append(pd.DataFrame({
                "strike": side["strike"],
                "type": kind,
                "open_interest": side["openInterest"].fillna(0),
                "iv": side["impliedVolatility"],
                "expiry": exp,
            }))
    if not frames:
        raise ValueError(f"no option expiries found for {symbol}")
    return pd.concat(frames, ignore_index=True), spot
