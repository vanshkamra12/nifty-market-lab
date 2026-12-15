"""Deterministic fault scenarios through the actual decoder, with cache invalidation."""
from __future__ import annotations

from marketlab.quality import check_quote
from marketlab.reader import FramePump, StreamProtocolError
from marketlab.wire import encode, hello_frame, stats_frame, tick_frame


def scenario(name: str = "resilience") -> list[dict]:
    if name not in {"resilience", "fragmented", "truncated"}:
        raise ValueError("unknown scenario")
    records = []
    cache: dict[str, float | None] = {}
    drops = 0
    pump = FramePump()

    def record(**details):
        records.append({"synthetic": True, **details})

    def receive(frame):
        nonlocal drops
        body = frame.body
        if body["_t"] == "h":
            cache.clear()
            drops = 0
            record(event="HELLO", epoch=list(frame.epoch), cache_entries=0)
        elif body["_t"] == "s":
            drops = body["dropped"]
            record(event="STATS", publisher_drops=drops, sequence_gap=0)
        elif body["_t"] == "t":
            age = frame.wall - body["recv_ts"] / 1000
            result = check_quote(body.get("bid"), body.get("ask"), age)
            mid = result.mid if frame.local_data_issue is None else None
            state = result.state if frame.local_data_issue is None else "INVALID"
            cache[body["canonical"]] = mid
            record(event="TICK", seq=body["seq"], state=state, mid=mid,
                   sequence_gap=frame.sequence_gap, publisher_drops=drops,
                   local_data_issue=frame.local_data_issue)

    def deliver(payload: bytes, now: float = 1000.0, fragmented: bool = False):
        try:
            chunks = [payload[i:i+7] for i in range(0, len(payload), 7)] if fragmented else [payload]
            for chunk in chunks:
                pump.feed(chunk, receive, received_wall=now, received_monotonic=now-999)
        except StreamProtocolError:
            cache.clear()
            record(event="PROTOCOL_FAULT", cache_entries=0)

    def tick(seq: int, **changes) -> bytes:
        return encode(tick_frame(seq, {"canonical": "SYNTH_CALL", "recv_ts": 1_000_000,
                                      "ltp": 100.5, "bid": 100.0, "ask": 101.0,
                                      "bid_qty": 10, "ask_qty": 10, **changes}))

    deliver(encode(hello_frame(42, 999, "synthetic")) + tick(1), fragmented=True)
    if name == "fragmented":
        deliver(tick(2) + tick(3), fragmented=True)
    elif name == "truncated":
        deliver(b'{"_t":"t"')
    else:
        deliver(tick(4))
        deliver(encode(stats_frame(4, 4, 3, 1)))
        deliver(tick(5, ask=None) + tick(6, bid=102))
        deliver(tick(7), now=1004)
        deliver(b"malformed\n" + tick(8))
        pump = FramePump()
        cache.clear()
        drops = 0
        record(event="RECONNECT", cache_entries=0)
        deliver(encode(hello_frame(43, 1004, "synthetic")) + tick(1, recv_ts=1_004_000), now=1004)
    try:
        pump.end_of_stream()
        record(event="CLEAN_EOF", cache_entries=len(cache))
    except StreamProtocolError:
        cache.clear()
        record(event="EOF_FAULT", cache_entries=0)
    return records
