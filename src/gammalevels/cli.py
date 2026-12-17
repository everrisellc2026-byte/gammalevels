"""Command-line interface: `gammalevels levels ...` and `gammalevels fetch ...`."""

from __future__ import annotations

import argparse
import json
import sys

from .data import fetch_yfinance, load_csv
from .futures import levels_to_futures
from .gex import compute_levels


def _fmt_money(x: float) -> str:
    sign = "-" if x < 0 else ""
    x = abs(x)
    for unit, div in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if x >= div:
            return f"{sign}${x / div:.2f}{unit}"
    return f"{sign}${x:.0f}"


def _fmt(x):
    return "n/a" if x is None else f"{x:,.2f}"


def _print_levels(levels, fut, name):
    print(f"Spot {levels.spot:,.2f} | net GEX {_fmt_money(levels.net_gex)} per 1% | {levels.regime}")
    rows = [("Call wall", levels.call_wall), ("Put wall", levels.put_wall),
            ("Zero gamma", levels.zero_gamma)]
    header = f"{'Level':<12}{'Underlying':>14}"
    if fut:
        header += f"{name:>14}"
    print(header)
    for label, val in rows:
        line = f"{label:<12}{_fmt(val):>14}"
        if fut:
            line += f"{_fmt(fut[label.lower().replace(' ', '_')]):>14}"
        print(line)
    print("Top strikes by |net GEX|:")
    for i, s in enumerate(levels.top_strikes):
        line = f"  {s['strike']:>10,.2f}  {_fmt_money(s['net_gex']):>10}"
        if fut:
            line += f"  -> {name} {fut['top_strikes'][i]:,.2f}"
        print(line)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="gammalevels", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    lv = sub.add_parser("levels", help="compute GEX levels from a chain CSV or a Yahoo symbol")
    src = lv.add_mutually_exclusive_group(required=True)
    src.add_argument("--csv", help="chain CSV (strike,type,open_interest,iv,expiry)")
    src.add_argument("--symbol", help="fetch from Yahoo Finance, e.g. SPY, QQQ, ^SPX")
    lv.add_argument("--spot", type=float, help="underlying price (required with --csv)")
    lv.add_argument("--asof", help="valuation time, ISO format (default: now)")
    lv.add_argument("--expiries", type=int, default=4, help="expiries to fetch with --symbol")
    lv.add_argument("--futures-price", type=float, help="current ES/NQ price to map levels")
    lv.add_argument("--futures-name", default="Futures", help="label, e.g. ES or NQ")
    lv.add_argument("--method", choices=["ratio", "basis"], default="ratio")
    lv.add_argument("--rate", type=float, default=0.0, help="risk-free rate, decimal")
    lv.add_argument("--json", action="store_true", help="print JSON instead of a table")

    fe = sub.add_parser("fetch", help="save a Yahoo Finance chain to CSV")
    fe.add_argument("symbol")
    fe.add_argument("-o", "--output", required=True)
    fe.add_argument("--expiries", type=int, default=4)

    args = p.parse_args(argv)

    if args.cmd == "fetch":
        chain, spot = fetch_yfinance(args.symbol, args.expiries)
        chain.to_csv(args.output, index=False)
        print(f"saved {len(chain)} rows to {args.output} (spot {spot:,.2f})")
        return 0

    if args.csv:
        if args.spot is None:
            p.error("--spot is required with --csv")
        chain, spot = load_csv(args.csv), args.spot
    else:
        chain, spot = fetch_yfinance(args.symbol, args.expiries)
        if args.spot:
            spot = args.spot

    levels = compute_levels(chain, spot, asof=args.asof, rate=args.rate)
    fut = levels_to_futures(levels, args.futures_price, args.method) if args.futures_price else None

    if args.json:
        out = levels.to_dict()
        if fut:
            out["futures"] = fut
        print(json.dumps(out, indent=2))
    else:
        _print_levels(levels, fut, args.futures_name)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
