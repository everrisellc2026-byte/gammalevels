# gammalevels

Free, open-source **gamma exposure (GEX)** levels from any options chain: call wall, put wall, zero-gamma flip and the biggest strikes, plus a one-line conversion of those levels to **ES / NQ futures** prices.

Most GEX dashboards are paid and closed. `gammalevels` shows exactly how every number is computed, so you can check it, change the assumptions, and plug it into your own tools.

```
$ gammalevels levels --symbol SPY --futures-price 6052 --futures-name ES
Spot 603.10 | net GEX $2.41B per 1% | positive gamma
Level           Underlying            ES
Call wall           610.00      6,121.75
Put wall            595.00      5,971.25
Zero gamma          598.42      6,005.50
```
*(illustrative output)*

## Install

```bash
pip install gammalevels            # core
pip install "gammalevels[yahoo]"   # + fetch chains from Yahoo Finance
```

Until it is on PyPI, install from GitHub:

```bash
pip install "git+https://github.com/everrisellc2026-byte/gammalevels"
```

## Use it from the command line

```bash
# From your own data (any broker / data vendor export)
gammalevels levels --csv chain.csv --spot 5000

# Fetch SPY from Yahoo and map levels to ES using the price ratio
gammalevels levels --symbol SPY --futures-price 6052 --futures-name ES

# SPX -> ES using the point basis instead of the ratio
gammalevels levels --csv spx.csv --spot 6010 --futures-price 6052 --method basis

# Machine-readable output
gammalevels levels --csv chain.csv --spot 5000 --json

# Save a Yahoo chain to CSV
gammalevels fetch QQQ -o qqq.csv --expiries 6
```

The CSV needs these columns:

| column | meaning |
|---|---|
| `strike` | strike price |
| `type` | `C`/`P` (or `call`/`put`) |
| `open_interest` | contracts |
| `iv` | implied volatility, decimal (0.18) or percent (18) |
| `expiry` | `YYYY-MM-DD` |

## Use it from Python

```python
import pandas as pd
from gammalevels import compute_levels, levels_to_futures, gex_profile

chain = pd.read_csv("chain.csv")
levels = compute_levels(chain, spot=5000)
print(levels.call_wall, levels.put_wall, levels.zero_gamma, levels.regime)

es = levels_to_futures(levels, futures_price=5030, method="basis")
profile = gex_profile(chain, spot=5000)   # net GEX at hypothetical prices, for plotting
```

## How it works

1. **Gamma** for every contract from Black-Scholes, using its implied volatility and time to 16:00 ET on expiry (0DTE floored at one hour).
2. **GEX per contract** = gamma x open interest x 100 x spot² x 1%, the dollar change in dealer delta for a 1% move.
3. **Sign convention:** dealers are assumed long calls and short puts, so calls count positive and puts negative. This is the standard public approximation, not real dealer positioning.
4. **Call wall / put wall:** strikes with the largest call and put GEX.
5. **Zero gamma:** spot is moved ±10% and net GEX recomputed; the flip is the zero crossing nearest spot.
6. **Futures mapping:** `ratio` multiplies by futures/underlying (SPY→ES, QQQ→NQ); `basis` adds the point spread (SPX→ES, NDX→NQ). Results round to the 0.25 tick.

## Limitations

- Open interest updates once a day; intraday positioning changes are not seen.
- The dealer sign convention is an assumption and can be wrong for a given strike.
- Free data (Yahoo) is delayed and sometimes has gaps. Check your data provider's terms.
- This is an educational tool, **not financial advice**.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md). Ideas on the roadmap:

- Loaders for more data sources (CBOE delayed quotes, Tradier, Polygon)
- Charm and vanna exposure
- Per-expiry breakdowns and a plotting helper
- Export of levels to TradingView / Sierra Chart formats

## License

MIT
