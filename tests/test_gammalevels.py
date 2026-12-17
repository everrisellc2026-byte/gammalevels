import json

import numpy as np
import pandas as pd
import pytest

from gammalevels import (bs_gamma, compute_levels, convert_level, gex_by_strike,
                         levels_to_futures)
from gammalevels.cli import main

ASOF = "2026-01-05T15:00:00Z"


def make_chain():
    """Synthetic chain: heavy call OI at 5100, heavy put OI at 4900."""
    strikes = np.arange(4800, 5201, 25)
    rows = []
    for k in strikes:
        rows.append({"strike": k, "type": "C", "open_interest": 1000, "iv": 0.15, "expiry": "2026-01-16"})
        rows.append({"strike": k, "type": "P", "open_interest": 1000, "iv": 0.17, "expiry": "2026-01-16"})
    df = pd.DataFrame(rows)
    df.loc[(df.strike == 5100) & (df.type == "C"), "open_interest"] = 20000
    df.loc[(df.strike == 4900) & (df.type == "P"), "open_interest"] = 25000
    return df


def test_gamma_matches_finite_difference_of_delta():
    from scipy.stats import norm
    s, k, iv, t = 100.0, 105.0, 0.2, 0.5

    def delta(x):
        d1 = (np.log(x / k) + 0.5 * iv**2 * t) / (iv * np.sqrt(t))
        return norm.cdf(d1)

    h = 1e-3
    fd = (delta(s + h) - delta(s - h)) / (2 * h)
    assert bs_gamma(s, k, iv, t) == pytest.approx(fd, rel=1e-5)


def test_gamma_invalid_inputs_are_zero():
    assert bs_gamma(100, 100, 0.0, 0.5) == 0.0
    assert bs_gamma(100, 100, 0.2, 0.0) == 0.0


def test_calls_positive_puts_negative():
    by = gex_by_strike(make_chain(), 5000, asof=ASOF)
    assert (by["call_gex"] >= 0).all()
    assert (by["put_gex"] <= 0).all()


def test_walls_and_flip():
    lv = compute_levels(make_chain(), 5000, asof=ASOF)
    assert lv.call_wall == 5100
    assert lv.put_wall == 4900
    assert lv.zero_gamma is not None
    assert 4850 < lv.zero_gamma < 5150


def test_iv_in_percent_is_accepted():
    a = make_chain()
    b = a.assign(iv=a["iv"] * 100)
    assert compute_levels(a, 5000, asof=ASOF).net_gex == pytest.approx(
        compute_levels(b, 5000, asof=ASOF).net_gex)


def test_missing_columns_raise():
    with pytest.raises(ValueError):
        compute_levels(pd.DataFrame({"strike": [1]}), 100, asof=ASOF)


def test_expired_rows_are_dropped():
    df = make_chain()
    old = df.assign(expiry="2025-12-01", open_interest=10**7)
    combined = pd.concat([df, old])
    assert compute_levels(combined, 5000, asof=ASOF).net_gex == pytest.approx(
        compute_levels(df, 5000, asof=ASOF).net_gex)


def test_convert_level():
    assert convert_level(500, 500, 5030, "ratio") == pytest.approx(5030)
    assert convert_level(5000, 5000, 5030, "basis") == 5030
    assert convert_level(None, 1, 1) is None
    with pytest.raises(ValueError):
        convert_level(1, 1, 1, "magic")


def test_levels_to_futures_rounds_to_tick():
    lv = compute_levels(make_chain(), 5000, asof=ASOF)
    fut = levels_to_futures(lv, 5031.1, "basis")
    assert fut["call_wall"] == 5131.0
    assert fut["zero_gamma"] % 0.25 == 0


def test_cli_json(tmp_path, capsys):
    path = tmp_path / "chain.csv"
    make_chain().to_csv(path, index=False)
    rc = main(["levels", "--csv", str(path), "--spot", "5000", "--asof", ASOF,
               "--futures-price", "5030", "--method", "basis", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["call_wall"] == 5100
    assert out["futures"]["call_wall"] == 5130


def test_cli_table(tmp_path, capsys):
    path = tmp_path / "chain.csv"
    make_chain().to_csv(path, index=False)
    main(["levels", "--csv", str(path), "--spot", "5000", "--asof", ASOF,
          "--futures-price", "5030", "--futures-name", "ES"])
    out = capsys.readouterr().out
    assert "Call wall" in out and "ES" in out
