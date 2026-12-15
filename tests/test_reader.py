"""Synthetic contract tests for the event-by-event paper input core."""
from __future__ import annotations

import json

import pytest

from marketlab.reader import FramePump, StreamProtocolError
from marketlab.wire import BUS_FIELDS, encode, hello_frame, stats_frame, tick_frame


def _hello() -> bytes:
    return encode(hello_frame(42, 100.0, "/tmp/test.sock"))


def _tick(seq: int, canonical: str = "NIFTY_INDEX", **extra) -> bytes:
    return encode(tick_frame(seq, {"canonical": canonical, "recv_ts": 100_000,
                                   "ltp": 25000.0, **extra}))


def _feed(pump, chunk, callback, *, wall=101.0, mono=7.0):
    return pump.feed(chunk, callback, received_wall=wall, received_monotonic=mono)


def test_real_wire_fields_and_one_frame_callback_before_next_decode():
    assert {"canonical", "recv_ts", "bid", "ask", "bid_qty", "ask_qty"} <= set(BUS_FIELDS)
    pump = FramePump()
    seen = []

    def on_frame(frame):
        seen.append(frame)
        if frame.body.get("_t") == "t" and frame.body["seq"] == 1:
            # The next tick was in the same socket read but has not been decoded.
            assert pump.last_data_seq == 1
            assert len(seen) == 2

    assert _feed(pump, _hello() + _tick(1) + _tick(2), on_frame) == 3
    assert [f.body.get("seq") for f in seen] == [None, 1, 2]
    assert all(f.epoch == (42, 100.0) for f in seen)
    assert all(f.wall == 101.0 and f.monotonic == 7.0 for f in seen)


def test_split_frame_and_truncated_eof():
    pump = FramePump()
    seen = []
    wire = _hello() + _tick(1)
    assert _feed(pump, wire[:20], seen.append) == 0
    assert _feed(pump, wire[20:], seen.append, wall=102.0, mono=8.0) == 2
    assert all(f.wall == 102.0 and f.monotonic == 8.0 for f in seen)
    pump.end_of_stream()
    assert pump.closed
    with pytest.raises(StreamProtocolError, match="already closed"):
        _feed(pump, _tick(2), seen.append)
    assert len(seen) == 2
    pump2 = FramePump()
    _feed(pump2, _hello() + b'{"_t":"t"', seen.append)
    with pytest.raises(StreamProtocolError, match="truncated"):
        pump2.end_of_stream()


def test_nan_in_irrelevant_tick_is_local_data_not_global_fault():
    pump = FramePump()
    seen = []
    raw = {"_t": "t", "seq": 1, "canonical": "NIFTY_INDEX",
           "recv_ts": 100_000, "iv": float("nan")}
    assert _feed(pump, _hello() + json.dumps(raw).encode() + b"\n", seen.append) == 2
    assert seen[1].local_data_issue is None
    assert not pump.faulted


@pytest.mark.parametrize("bad", [b"not-json\n", b"[]\n", b'{"_t":"x","seq":1}\n',
                                     b'{"_t":"h","pid":2}\n'])
def test_malformed_envelopes_fault_closed(bad):
    pump = FramePump()
    _feed(pump, _hello(), lambda _: None)
    with pytest.raises(StreamProtocolError):
        _feed(pump, bad, lambda _: None)
    assert pump.faulted
    with pytest.raises(StreamProtocolError, match="already faulted"):
        _feed(pump, _tick(1), lambda _: None)


def test_missing_hello_duplicate_hello_and_oversize():
    with pytest.raises(StreamProtocolError, match="before HELLO"):
        _feed(FramePump(), _tick(1), lambda _: None)
    pump = FramePump()
    _feed(pump, _hello(), lambda _: None)
    with pytest.raises(StreamProtocolError, match="duplicate HELLO"):
        _feed(pump, _hello(), lambda _: None)
    with pytest.raises(StreamProtocolError, match="too long"):
        _feed(FramePump(), b"x" * 16_385, lambda _: None)


def test_data_sequence_gap_and_stats_are_distinct():
    pump = FramePump()
    seen = []
    payload = (_hello() + _tick(10) + encode(stats_frame(12, 12, 0, 1))
               + _tick(13))
    _feed(pump, payload, seen.append)
    assert seen[2].stats_ahead == 2
    assert seen[2].sequence_gap == 0
    assert seen[3].sequence_gap == 2
    assert seen[3].stats_ahead == 0


def test_invalid_tick_is_local_but_bad_data_sequence_is_global():
    pump = FramePump()
    seen = []
    _feed(pump, _hello() + _tick(1, canonical="") + _tick(2, bid=float("nan")), seen.append)
    assert seen[1].local_data_issue == "invalid_canonical"
    assert seen[2].local_data_issue == "invalid_bid"
    with pytest.raises(StreamProtocolError, match="non-increasing"):
        _feed(pump, _tick(2), seen.append)


def test_callback_exception_stops_processing_later_frames_in_same_read():
    pump = FramePump()
    seen = []

    def callback(frame):
        seen.append(frame.body.get("seq"))
        if frame.body.get("seq") == 1:
            raise RuntimeError("consumer failed")

    with pytest.raises(RuntimeError, match="consumer failed"):
        _feed(pump, _hello() + _tick(1) + _tick(2), callback)
    assert seen == [None, 1]
    assert pump.faulted


def test_eof_before_hello_is_fault():
    with pytest.raises(StreamProtocolError, match="before HELLO"):
        FramePump().end_of_stream()


def test_batch_receipt_stamp_does_not_move_when_first_callback_is_slow():
    pump = FramePump()
    seen = []
    processing_clock = [101.0]

    def callback(frame):
        seen.append(frame)
        if frame.body.get("seq") == 1:
            processing_clock[0] += 0.5

    _feed(pump, _hello() + _tick(1) + _tick(2), callback,
          wall=processing_clock[0], mono=7.0)
    assert processing_clock[0] == 101.5
    assert [f.wall for f in seen] == [101.0, 101.0, 101.0]


def test_reentrant_callback_faults_and_stops_outer_batch():
    pump = FramePump()
    seen = []

    def callback(frame):
        seen.append(frame.body.get("seq"))
        if frame.body.get("seq") == 1:
            _feed(pump, _tick(99), callback)

    with pytest.raises(StreamProtocolError, match="reentrant"):
        _feed(pump, _hello() + _tick(1) + _tick(2), callback)
    assert seen == [None, 1]
    assert pump.faulted


def test_swallowed_reentrant_exception_still_stops_outer_batch():
    pump = FramePump()
    seen = []

    def callback(frame):
        seen.append(frame.body.get("seq"))
        if frame.body.get("seq") == 1:
            with pytest.raises(StreamProtocolError, match="reentrant"):
                _feed(pump, _tick(99), callback)

    with pytest.raises(StreamProtocolError, match="state changed"):
        _feed(pump, _hello() + _tick(1) + _tick(2), callback)
    assert seen == [None, 1]
    assert pump.faulted


def test_fault_cannot_be_cleared_by_eof():
    pump = FramePump()
    _feed(pump, _hello(), lambda _: None)
    with pytest.raises(StreamProtocolError):
        _feed(pump, b"bad\n", lambda _: None)
    with pytest.raises(StreamProtocolError, match="already faulted"):
        pump.end_of_stream()


def test_zero_spot_is_local_data_issue_and_empty_recv_closes():
    pump = FramePump()
    seen = []
    _feed(pump, _hello() + _tick(1, ltp=0.0), seen.append)
    assert seen[1].local_data_issue == "invalid_ltp"
    assert _feed(pump, b"", seen.append) == 0
    assert pump.closed


def test_large_incomplete_chunk_is_rejected_before_buffering():
    pump = FramePump()
    with pytest.raises(StreamProtocolError, match="too long"):
        _feed(pump, b"x" * 5_000_000, lambda _: None)
    assert pump.faulted
    assert len(pump._pending) <= 16_384


def test_many_valid_frames_are_processed_without_retaining_the_chunk():
    pump = FramePump()
    seen = []
    payload = _hello() + b"".join(_tick(i) for i in range(1, 12_001))
    assert len(payload) > 789_000
    assert _feed(pump, payload, seen.append) == 12_001
    assert len(pump._pending) == 0
    assert seen[-1].body["seq"] == 12_000
