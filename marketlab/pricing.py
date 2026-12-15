"""Selected Black-76 price helpers from the original project.

Caller preconditions (not enforced here): forward, strike and volatility must
be positive finite inputs; time is years. These extracted functions are not an
untrusted-input API.
The default rate is an illustrative constant, not a current market rate.
These are model prices, never executable quotes. No market calendars included.
See docs/provenance.md for the extraction boundary.
"""
from __future__ import annotations
import math
RISK_FREE_RATE = 0.065
SQRT_2PI = math.sqrt(2 * math.pi)

def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

def normal_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / SQRT_2PI

def _d1_d2(forward: float, strike: float, sigma: float, t: float) -> tuple[float, float]:
    sig_sqrt_t = sigma * math.sqrt(t)
    d1 = (math.log(forward / strike) + 0.5 * sigma * sigma * t) / sig_sqrt_t
    return d1, d1 - sig_sqrt_t

def black76_price(
    forward: float, strike: float, sigma: float, t: float,
    is_call: bool, rate: float = RISK_FREE_RATE,
) -> float:
    """Undiscounted-forward option price, discounted at `rate`."""
    if t <= 0 or sigma <= 0:
        intrinsic = (forward - strike) if is_call else (strike - forward)
        return max(intrinsic, 0.0) * math.exp(-rate * max(t, 0.0))
    d1, d2 = _d1_d2(forward, strike, sigma, t)
    disc = math.exp(-rate * t)
    if is_call:
        return disc * (forward * normal_cdf(d1) - strike * normal_cdf(d2))
    return disc * (strike * normal_cdf(-d2) - forward * normal_cdf(-d1))

def forward_from_parity(
    call_mid: float, put_mid: float, strike: float, t: float,
    rate: float = RISK_FREE_RATE,
) -> float:
    """C - P = (F - K) * e^(-rT)  ->  F. Model-free: uses only quotes."""
    return strike + (call_mid - put_mid) * math.exp(rate * t)
