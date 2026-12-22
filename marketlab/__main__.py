"""Deterministic synthetic replay through the extracted event decoder."""
from __future__ import annotations

import argparse
import json
import random

from marketlab.quality import check_quote
from marketlab.reader import FramePump
from marketlab.wire import encode, hello_frame, tick_frame


def replay(steps: int = 12, seed: int = 42) -> list[dict]:
    rng = random.Random(seed)
    pump = FramePump()
    records: list[dict] = []
    start = 1_700_000_000.0

    def receive(frame):
        if frame.body["_t"] != "t":
            return
        body = frame.body
        quality = check_quote(body.get("bid"), body.get("ask"), 0.0)
        records.append({"synthetic": True, "seq": body["seq"],
                        "instrument": body["canonical"], "state": quality.state,
                        "mid": quality.mid, "sequence_gap": frame.sequence_gap,
                        "local_data_issue": frame.local_data_issue})

    pump.feed(encode(hello_frame(42, start, "synthetic-only")), receive,
              received_wall=start, received_monotonic=0.0)
    for seq in range(1, steps + 1):
        mid = round(100 + rng.uniform(-2, 2), 2)
        bid, ask = round(mid - .2, 2), round(mid + .2, 2)
        if seq % 7 == 0:
            ask = None
        elif seq % 5 == 0:
            bid, ask = ask, bid
        body = tick_frame(seq, {"canonical": "SYNTH_NIFTY_CALL", "recv_ts": int((start + seq) * 1000),
                                "ltp": mid, "bid": bid, "ask": ask,
                                "bid_qty": 10, "ask_qty": 10})
        pump.feed(encode(body), receive, received_wall=start + seq,
                  received_monotonic=float(seq))
    pump.end_of_stream()
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scenario", choices=["basic", "resilience", "fragmented", "truncated"], default="basic")
    args = parser.parse_args()
    if not 1 <= args.steps <= 100_000:
        parser.error("steps must be between 1 and 100000")
    from marketlab.scenarios import scenario
    rows = replay(args.steps, args.seed) if args.scenario == "basic" else scenario(args.scenario)
    for record in rows:
        print(json.dumps(record, allow_nan=False))


if __name__ == "__main__":
    main()
