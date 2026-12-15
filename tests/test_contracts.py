import math

import pytest

from marketlab.payoff import call_vertical
from marketlab.pricing import black76_price
from marketlab.quality import check_quote
from marketlab.reader import FramePump
from marketlab.wire import encode, hello_frame, tick_frame


def test_extreme_spot_saturates_vertical_without_cancellation():
    for spot in (26200, 1e20, 1e308):
        assert call_vertical(spot, 26000, 26200, 65) == 135
        assert call_vertical(spot, 26000, 26200, 65, bull=False) == -135


@pytest.mark.parametrize('threshold', [float('nan'), float('inf'), -1, True])
def test_invalid_stale_configuration_fails_explicitly(threshold):
    with pytest.raises(ValueError):
        check_quote(100, 101, 1e9, stale_after=threshold)


def test_independent_atm_reference_requires_positive_time_value():
    assert black76_price(100, 100, .2, 1, True, 0) == pytest.approx(7.9655674554, abs=1e-9)
    assert black76_price(100, 100, .2, 1, False, 0) == pytest.approx(7.9655674554, abs=1e-9)
    assert black76_price(100, 100, 0, 1, True, 0) == 0
    assert black76_price(120, 100, .2, 0, True, 0) == 20


@pytest.mark.parametrize('forward,strike,sigma,time,rate', [
    (1e-300, 1e300, .2, 1, 0), (100,100,1e308,1,0),
    (100,100,.2,1,-1000), (float('nan'),100,.2,1,0),
])
def test_unsupported_numerical_domains_fail(forward,strike,sigma,time,rate):
    with pytest.raises(ValueError):
        black76_price(forward,strike,sigma,time,True,rate)


@pytest.mark.parametrize('rate', [-.05, 0, .1])
def test_financial_invariants_and_homogeneity(rate):
    f, k, sigma, t = 100, 105, .25, .5
    c = black76_price(f,k,sigma,t,True,rate)
    p = black76_price(f,k,sigma,t,False,rate)
    assert c-p == pytest.approx(math.exp(-rate*t)*(f-k),abs=1e-10)
    assert black76_price(3*f,3*k,sigma,t,True,rate) == pytest.approx(3*c,abs=1e-9)
    left=black76_price(f,k-10,sigma,t,True,rate)
    right=black76_price(f,k+10,sigma,t,True,rate)
    assert left >= c >= right >= 0
    assert c <= (left+right)/2


def test_negative_quantities_are_local_issues_not_global_protocol_faults():
    pump=FramePump(); seen=[]
    payload=encode(hello_frame(42,100,'synthetic'))+encode(tick_frame(1,{'canonical':'SYNTH','recv_ts':100,'bid_qty':-7}))
    pump.feed(payload,seen.append,received_wall=101,received_monotonic=1)
    assert seen[-1].local_data_issue=='invalid_bid_qty'
    assert not pump.faulted
