"""Local synthetic quote checks; never a trade-quality certification."""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class QuoteCheck:
    state: str
    mid: float | None = None
    spread: float | None = None


def finite(value: object) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except (ValueError, OverflowError):
        return False


def check_quote(bid: object, ask: object, age: object, *,
                stale_after: float = 2.0) -> QuoteCheck:
    """Age is a local, monotonic elapsed time in seconds, not exchange latency."""
    if not finite(stale_after) or stale_after < 0:
        raise ValueError("stale_after must be a finite nonnegative number")
    if not finite(age) or age < 0:
        return QuoteCheck("CLOCK_UNKNOWN")
    if age > stale_after:
        return QuoteCheck("STALE")
    if bid is None or ask is None:
        return QuoteCheck("MISSING_SIDE")
    if not finite(bid) or not finite(ask) or bid <= 0 or ask <= 0:
        return QuoteCheck("INVALID")
    if bid > ask:
        return QuoteCheck("CROSSED")
    return QuoteCheck("OBSERVED", bid + (ask - bid) / 2, ask - bid)
