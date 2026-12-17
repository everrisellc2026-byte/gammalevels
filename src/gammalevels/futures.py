"""Translate price levels from an index/ETF (SPX, SPY, NDX, QQQ) to futures (ES, NQ)."""

from __future__ import annotations

from .gex import GexLevels


def convert_level(level, underlying_price, futures_price, method="ratio"):
    """Map one price level from the underlying to the futures contract.

    method="ratio": level * futures_price / underlying_price  (works for SPY->ES, QQQ->NQ)
    method="basis": level + (futures_price - underlying_price) (SPX->ES, NDX->NQ)
    """
    if level is None:
        return None
    if underlying_price <= 0 or futures_price <= 0:
        raise ValueError("prices must be positive")
    if method == "ratio":
        return level * futures_price / underlying_price
    if method == "basis":
        return level + (futures_price - underlying_price)
    raise ValueError("method must be 'ratio' or 'basis'")


def levels_to_futures(levels: GexLevels, futures_price: float, method="ratio",
                      tick=0.25) -> dict:
    """Convert every price level in a GexLevels result, rounded to the futures tick."""

    def conv(x):
        v = convert_level(x, levels.spot, futures_price, method)
        return None if v is None else round(round(v / tick) * tick, 2)

    return {
        "futures_price": futures_price,
        "call_wall": conv(levels.call_wall),
        "put_wall": conv(levels.put_wall),
        "zero_gamma": conv(levels.zero_gamma),
        "top_strikes": [conv(s["strike"]) for s in levels.top_strikes],
    }
