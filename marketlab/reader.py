"""Bounded, event-by-event decoder for the recorder's Unix tick bus.

This module does not connect to a broker, choose a trade or calculate P&L.
The caller receives each frame before the next line from the same read is
decoded, so a spot-frame decision cannot accidentally use later quotes.
"""
from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass

MAX_FRAME_BYTES = 16_384


class StreamProtocolError(ValueError):
    """A wire or envelope fault; the caller must invalidate its stream state."""


@dataclass(frozen=True)
class ObservedFrame:
    body: dict
    wall: float
    monotonic: float
    epoch: tuple[int, float]
    sequence_gap: int = 0
    stats_ahead: int = 0
    local_data_issue: str | None = None


def _int(value: object, *, minimum: int = 0) -> bool:
    return type(value) is int and value >= minimum


def _finite_number(value: object, *, positive: bool = False) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value) and (not positive or value > 0)
    except (OverflowError, ValueError):
        return False


def _tick_issue(body: dict) -> str | None:
    """Identify local data problems without discarding the whole bus frame."""
    canonical = body.get("canonical")
    if not isinstance(canonical, str) or not canonical or len(canonical) > 256:
        return "invalid_canonical"
    if not _finite_number(body.get("recv_ts"), positive=True):
        return "invalid_recv_ts"
    for key in ("bid", "ask", "ltp", "recv_ts", "bid_qty", "ask_qty"):
        value = body.get(key)
        if value is not None and not _finite_number(value, positive=key in ("bid", "ask", "ltp")):
            return f"invalid_{key}"
        if key in ("bid_qty", "ask_qty") and value is not None and value < 0:
            return f"invalid_{key}"
    return None


class FramePump:
    """Incrementally decode one connection; callback order is wire order."""

    def __init__(self) -> None:
        self._pending = bytearray()
        self.epoch: tuple[int, float] | None = None
        self.last_data_seq: int | None = None
        self.faulted = False
        self.closed = False
        self._feeding = False

    def feed(self, chunk: bytes, on_frame: Callable[[ObservedFrame], None], *,
             received_wall: float, received_monotonic: float) -> int:
        if self.faulted:
            raise StreamProtocolError("stream already faulted")
        if self.closed:
            raise StreamProtocolError("stream already closed")
        if self._feeding:
            self.faulted = True
            raise StreamProtocolError("reentrant feed")
        if not isinstance(chunk, bytes):
            raise TypeError("chunk must be bytes")
        if not _finite_number(received_wall, positive=True) or not _finite_number(received_monotonic):
            raise ValueError("invalid caller receipt timestamp")
        if not chunk:
            self.end_of_stream()
            return 0
        self._feeding = True
        try:
            count = 0
            start = 0
            while start < len(chunk):
                end = chunk.find(b"\n", start)
                segment_end = len(chunk) if end < 0 else end
                if len(self._pending) + segment_end - start > MAX_FRAME_BYTES:
                    raise StreamProtocolError("frame too long")
                self._pending.extend(chunk[start:segment_end])
                if end < 0:
                    return count
                line = bytes(self._pending)
                self._pending.clear()
                observed = self._decode(line, received_wall, received_monotonic)
                # Deliberately call before decoding another line from this chunk.
                on_frame(observed)
                if self.faulted or self.closed:
                    raise StreamProtocolError("stream state changed during callback")
                count += 1
                start = end + 1
            return count
        except BaseException:
            self.faulted = True
            raise
        finally:
            self._feeding = False

    def _decode(self, line: bytes, received_wall: float,
                received_monotonic: float) -> ObservedFrame:
        try:
            body = json.loads(line)
        except (ValueError, UnicodeDecodeError, RecursionError) as exc:
            raise StreamProtocolError("invalid JSON") from exc
        if not isinstance(body, dict):
            raise StreamProtocolError("frame must be an object")
        kind = body.get("_t")
        if kind == "h":
            if self.epoch is not None:
                raise StreamProtocolError("duplicate HELLO")
            pid, started = body.get("pid"), body.get("started_at")
            fields = body.get("fields")
            if not _int(pid, minimum=1) or not _finite_number(started, positive=True):
                raise StreamProtocolError("invalid HELLO identity")
            required = {"canonical", "recv_ts", "ltp", "bid", "ask", "bid_qty", "ask_qty"}
            if (not isinstance(fields, list) or not all(isinstance(x, str) for x in fields)
                    or not required.issubset(fields)):
                raise StreamProtocolError("invalid HELLO fields")
            self.epoch = (pid, float(started))
            gap = ahead = 0
            issue = None
        else:
            if self.epoch is None:
                raise StreamProtocolError("frame before HELLO")
            seq = body.get("seq")
            if not _int(seq, minimum=0):
                raise StreamProtocolError("invalid sequence")
            gap = ahead = 0
            issue = None
            if kind in ("t", "e"):
                if seq == 0 or (self.last_data_seq is not None and seq <= self.last_data_seq):
                    raise StreamProtocolError("non-increasing data sequence")
                if self.last_data_seq is not None:
                    gap = max(0, seq - self.last_data_seq - 1)
                self.last_data_seq = seq
                if kind == "t":
                    issue = _tick_issue(body)
                elif not isinstance(body.get("event"), str) or not body["event"]:
                    raise StreamProtocolError("invalid event name")
            elif kind == "s":
                for key in ("published", "dropped", "subscribers"):
                    if not _int(body.get(key)):
                        raise StreamProtocolError(f"invalid stats {key}")
                if self.last_data_seq is not None:
                    ahead = max(0, seq - self.last_data_seq)
            else:
                raise StreamProtocolError("unknown frame type")
        assert self.epoch is not None
        return ObservedFrame(body, received_wall, received_monotonic,
                             self.epoch, gap, ahead, issue)

    def end_of_stream(self) -> None:
        """EOF is explicit; a partial tail can never be treated as a frame."""
        if self.faulted:
            raise StreamProtocolError("stream already faulted")
        if self.closed:
            raise StreamProtocolError("stream already closed")
        if self._pending:
            self.faulted = True
            raise StreamProtocolError("truncated final frame")
        if self.epoch is None:
            self.faulted = True
            raise StreamProtocolError("EOF before HELLO")
        self.closed = True
