"""Hardened Black–76 teaching implementation, derived from the private platform.

Supported domain: forward/strike [1e-6, 1e9], sigma=0 or [1e-6, 5],
T=0 or [1e-8, 30] years, rate [-0.5, 0.5]. Unsupported inputs raise ValueError.
These explicit numerical limits are software contracts, not market rules.
Model prices are never executable quotes. Default rate is illustrative.
"""
from __future__ import annotations

import math

RISK_FREE_RATE = 0.065
SQRT_2PI = math.sqrt(2 * math.pi)


def normal_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def normal_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / SQRT_2PI


def _number(value: object) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _domain(forward: float, strike: float, sigma: float, t: float, rate: float) -> None:
    if not all(_number(x) for x in (forward, strike, sigma, t, rate)):
        raise ValueError("pricing inputs must be finite numbers")
    if not (1e-6 <= forward <= 1e9 and 1e-6 <= strike <= 1e9):
        raise ValueError("forward and strike outside supported numerical domain")
    if not ((sigma == 0 or 1e-6 <= sigma <= 5) and (t == 0 or 1e-8 <= t <= 30)):
        raise ValueError("volatility or time outside supported numerical domain")
    if not -0.5 <= rate <= 0.5:
        raise ValueError("rate outside supported numerical domain")


def _d1_d2(forward: float, strike: float, sigma: float, t: float) -> tuple[float, float]:
    vol = sigma * math.sqrt(t)
    d1 = (math.log(forward) - math.log(strike)) / vol + 0.5 * vol
    return d1, d1 - vol


def black76_price(forward: float, strike: float, sigma: float, t: float,
                  is_call: bool, rate: float = RISK_FREE_RATE) -> float:
    """European forward option price discounted by exp(-rT), in index points."""
    _domain(forward, strike, sigma, t, rate)
    if type(is_call) is not bool:
        raise ValueError("is_call must be a boolean")
    discount = math.exp(-rate * t)
    intrinsic = discount * max(forward - strike if is_call else strike - forward, 0)
    if t == 0 or sigma == 0:
        return intrinsic
    d1, d2 = _d1_d2(forward, strike, sigma, t)
    price = discount * (forward * normal_cdf(d1) - strike * normal_cdf(d2) if is_call
                        else strike * normal_cdf(-d2) - forward * normal_cdf(-d1))
    # Enforce analytic no-arbitrage bounds against floating-point cancellation.
    return min(discount * (forward if is_call else strike), max(intrinsic, price))


def forward_from_parity(call_mid: float, put_mid: float, strike: float, t: float,
                        rate: float = RISK_FREE_RATE) -> float:
    """Volatility-independent parity under matching European/discount conventions.

    Requires call/put prices, strike, rate and time for the same expiry. A
    mid-based implied forward is an illustration, not an executable price.
    """
    _domain(strike, strike, 0, t, rate)
    if not all(_number(x) and x >= 0 for x in (call_mid, put_mid)):
        raise ValueError("option prices must be finite and nonnegative")
    result = strike + (call_mid - put_mid) * math.exp(rate * t)
    if not math.isfinite(result) or result <= 0:
        raise ValueError("parity inputs imply an unsupported forward")
    return result
