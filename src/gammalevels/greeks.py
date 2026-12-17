"""Black-Scholes gamma, vectorised with numpy."""

from __future__ import annotations

import numpy as np
from scipy.stats import norm


def bs_gamma(spot, strike, iv, t_years, rate=0.0, div_yield=0.0):
    """Black-Scholes gamma (same for calls and puts).

    All arguments may be scalars or numpy arrays (broadcast together).
    Rows with non-positive IV or time return 0.
    """
    spot = np.asarray(spot, dtype=float)
    strike = np.asarray(strike, dtype=float)
    iv = np.asarray(iv, dtype=float)
    t = np.asarray(t_years, dtype=float)

    valid = (iv > 0) & (t > 0) & (strike > 0) & (spot > 0)
    iv_s = np.where(valid, iv, 1.0)
    t_s = np.where(valid, t, 1.0)
    k_s = np.where(valid, strike, 1.0)
    s_s = np.where(valid, spot, 1.0)

    sqrt_t = np.sqrt(t_s)
    d1 = (np.log(s_s / k_s) + (rate - div_yield + 0.5 * iv_s**2) * t_s) / (iv_s * sqrt_t)
    gamma = np.exp(-div_yield * t_s) * norm.pdf(d1) / (s_s * iv_s * sqrt_t)
    return np.where(valid, gamma, 0.0)
