"""Small synthetic producer for exercising the real extracted decoder.

This is a demo wire subset, not the production publisher implementation.
"""
import json

BUS_FIELDS = ("canonical", "recv_ts", "ltp", "bid", "ask", "bid_qty", "ask_qty")


def encode(frame: dict) -> bytes:
    return (json.dumps(frame, separators=(",", ":")) + "\n").encode()


def hello_frame(pid: int, started_at: float, sock: str) -> dict:
    return {"_t": "h", "pid": pid, "started_at": started_at,
            "socket": sock, "fields": list(BUS_FIELDS)}


def tick_frame(seq: int, event: dict) -> dict:
    return {"_t": "t", "seq": seq, **event}


def stats_frame(seq: int, published: int, dropped: int, subscribers: int) -> dict:
    return {"_t": "s", "seq": seq, "published": published,
            "dropped": dropped, "subscribers": subscribers}
