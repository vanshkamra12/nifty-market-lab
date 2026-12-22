"""Record extracted parser limits across Python JSON decoder implementations."""
import pytest

from marketlab.reader import FramePump, StreamProtocolError


def test_deep_nonobject_json_faults_within_frame_size_limit():
    pump = FramePump()
    # Python implementations can either hit recursion limits or parse this list.
    # A top-level list is never a valid bus frame in either case.
    with pytest.raises(StreamProtocolError):
        pump.feed(b"[" * 4000 + b"0" + b"]" * 4000 + b"\n", lambda _: None,
                  received_wall=1.0, received_monotonic=1.0)
    assert pump.faulted


def test_json_recursion_error_still_faults_the_pump(monkeypatch):
    def exhausted_decoder(_):
        raise RecursionError("synthetic decoder recursion limit")

    monkeypatch.setattr("marketlab.reader.json.loads", exhausted_decoder)
    pump = FramePump()
    with pytest.raises(StreamProtocolError) as exc:
        pump.feed(b"{}\n", lambda _: None, received_wall=1.0, received_monotonic=1.0)
    assert pump.faulted
    assert isinstance(exc.value.__cause__, RecursionError)
