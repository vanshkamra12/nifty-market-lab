"""Expiry payoff arithmetic only: no execution, costs, tax or return estimate."""
from __future__ import annotations

import math


def call_vertical(spot: float, low: float, high: float, premium: float,
                  *, bull: bool = True) -> float:
    values = (spot, low, high, premium)
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in values):
        raise ValueError("inputs must be finite numbers")
    if spot < 0 or low <= 0 or high <= low or not 0 <= premium <= high - low:
        raise ValueError("invalid spread geometry or premium")
    # Saturate before subtracting: large intrinsic legs lose their strike gap
    # to floating-point cancellation when evaluated separately.
    bull_value = min(max(spot - low, 0), high - low) - premium
    return bull_value if bull else -bull_value
