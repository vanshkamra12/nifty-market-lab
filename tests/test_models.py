import math

import pytest

from marketlab.__main__ import replay
from marketlab.payoff import call_vertical
from marketlab.pricing import black76_price, forward_from_parity
from marketlab.quality import check_quote


@pytest.mark.parametrize("spot", [0, 25900, 26000, 26065, 26100, 26200, 27000, 100000])
def test_opposite_verticals_cancel_before_costs(spot):
    bull = call_vertical(spot, 26000, 26200, 65)
    bear = call_vertical(spot, 26000, 26200, 65, bull=False)
    assert bull + bear == 0
    assert -65 <= bull <= 135


def test_breakeven_and_expiry_payoff_limits():
    assert call_vertical(26065, 26000, 26200, 65) == 0
    assert call_vertical(25000, 26000, 26200, 65) == -65
    assert call_vertical(27000, 26000, 26200, 65) == 135
    with pytest.raises(ValueError):
        call_vertical(float("nan"), 26000, 26200, 65)
    with pytest.raises(ValueError):
        call_vertical(26000, 26200, 26000, 65)


@pytest.mark.parametrize("forward,strike,sigma,t,rate", [
    (25000, 25000, .15, 30/365, .06),
    (25000, 24000, .4, 1/365, .02),
    (25000, 26000, .05, 1.0, .0),
])
def test_black76_parity_monotonicity_and_bounds(forward, strike, sigma, t, rate):
    call = black76_price(forward, strike, sigma, t, True, rate)
    put = black76_price(forward, strike, sigma, t, False, rate)
    disc = math.exp(-rate*t)
    assert call - put == pytest.approx(disc * (forward - strike), abs=1e-9)
    assert 0 <= call <= disc * forward
    assert 0 <= put <= disc * strike
    assert forward_from_parity(call, put, strike, t, rate) == pytest.approx(forward)
    assert black76_price(forward, strike, sigma*1.1, t, True, rate) >= call - 1e-9


@pytest.mark.parametrize("bid,ask,age,state", [
    (10, 11, 0, "OBSERVED"), (11, 10, 0, "CROSSED"),
    (None, 11, 0, "MISSING_SIDE"), (10, None, 0, "MISSING_SIDE"),
    (0, 11, 0, "INVALID"), (float("nan"), 11, 0, "INVALID"),
    (10, 11, 3, "STALE"), (10, 11, -1, "CLOCK_UNKNOWN"),
])
def test_invalid_quotes_never_produce_mid(bid, ask, age, state):
    result = check_quote(bid, ask, age)
    assert result.state == state
    assert (result.mid is not None) == (state == "OBSERVED")


def test_replay_reproducible_and_missingness_preserved():
    assert replay(20, 42) == replay(20, 42)
    rows = replay(7)
    assert len(rows) == 7
    assert rows[4]["state"] == "CROSSED"
    assert rows[6]["state"] == "MISSING_SIDE"
    assert rows[6]["mid"] is None
    assert all(row["synthetic"] for row in rows)


def test_extreme_finite_quotes_keep_a_finite_mid():
    result = check_quote(1e308, 1e308, 0)
    assert result.state == "OBSERVED"
    assert result.mid == 1e308
    assert math.isfinite(result.mid)
