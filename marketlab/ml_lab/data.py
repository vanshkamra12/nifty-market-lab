"""Seeded synthetic frames and strictly past-observable features."""
from __future__ import annotations

import math
import random
import statistics
from collections import deque

from marketlab.quality import check_quote
from marketlab.reader import FramePump
from marketlab.wire import encode, hello_frame, stats_frame, tick_frame

FEATURES = tuple(
    f"{name}_{window}"
    for name in ("event_rate", "interarrival_std", "quote_age_mean", "quote_age_p90")
    for window in (10, 30, 60)
) + ("bad_quote_fraction_30", "gap_count_60", "publisher_drop_count_60")


def poisson(rng: random.Random, rate: float) -> int:
    limit, product, count = math.exp(-rate), 1.0, 0
    while product > limit:
        product *= rng.random()
        count += 1
    return count - 1


def simulate(seed: int, spec: dict, *, stress: bool = False) -> list[dict]:
    """Only decoded observations leave this function; no latent state escapes."""
    rng, pump, queue = random.Random(seed), FramePump(), deque()
    config, start = spec["generator"], 1_700_000_000.0
    capacity = rng.randint(*config["stress_capacity_range_inclusive" if stress else "normal_capacity_range_inclusive"])
    observations: list[dict] = []
    published = dropped = previous_dropped = 0
    burst, outage = False, 0

    def receive(frame):
        nonlocal previous_dropped
        body, timestamp = frame.body, frame.monotonic
        if body["_t"] == "t":
            age = frame.wall - body["recv_ts"] / 1000.0
            quality = check_quote(body["bid"], body["ask"], age)
            observations.append({"kind": "tick", "time": timestamp,
                                 "age": age, "bad": quality.state != "OBSERVED",
                                 "gap": frame.sequence_gap, "drops": 0})
        elif body["_t"] == "s":
            increment = body["dropped"] - previous_dropped
            previous_dropped = body["dropped"]
            observations.append({"kind": "stats", "time": timestamp,
                                 "gap": 0, "drops": increment})

    pump.feed(encode(hello_frame(1, start, "synthetic-ml")), receive,
              received_wall=start, received_monotonic=0.0)
    for second in range(1, spec["session_seconds"] + 1):
        if burst:
            burst = not (rng.random() < config["burst_end_probability_per_second"])
        else:
            probability = config["stress_burst_start_probability_per_second" if stress else "burst_start_probability_per_second"]
            burst = rng.random() < probability
        rate = config["burst_arrival_rate" if burst else "base_arrival_rate"]
        queue.extend([second - 1.0] * poisson(rng, rate))
        delivered = [queue.popleft() for _ in range(min(capacity, len(queue)))]
        while len(queue) > config["pending_buffer_size"]:
            queue.pop()
            dropped += 1
        outage_probability = config["stress_sudden_outage_probability_per_second" if stress else "normal_sudden_outage_probability_per_second"]
        if outage == 0 and rng.random() < outage_probability:
            outage = config["outage_seconds"]
        for index, generated_at in enumerate(delivered):
            published += 1
            lost = rng.random() < config["independent_subscriber_loss_probability"]
            if outage or lost:
                continue
            received_at = second - 1 + (index + 0.7 + 0.3 * rng.random()) / (len(delivered) + 1)
            bid, ask = 99.8, 100.2
            if rng.random() < config["quote_fault_probability"]:
                if rng.random() < 0.5:
                    ask = None
                else:
                    bid, ask = ask, bid
            tick = tick_frame(published, {"canonical": "SYNTH_TELEMETRY", "recv_ts": int(round((start + generated_at) * 1000)),
                                         "ltp": 100.0, "bid": bid, "ask": ask,
                                         "bid_qty": 10, "ask_qty": 10})
            pump.feed(encode(tick), receive, received_wall=start + received_at,
                      received_monotonic=received_at)
        pump.feed(encode(stats_frame(published, published, dropped, 1)), receive,
                  received_wall=start + second, received_monotonic=float(second))
        outage = max(0, outage - 1)
    pump.end_of_stream()
    return observations


def percentile90(values: list[float]) -> float:
    """Linear interpolation, matching NumPy's default quantile convention."""
    ordered = sorted(values)
    position = (len(ordered) - 1) * 0.9
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


def features_at(observations: list[dict], decision: float) -> list[float | None]:
    # Filter before *all* aggregation, including counters and intervals.
    past = [event for event in observations if decision - 60 < event["time"] <= decision]
    ticks = [event for event in past if event["kind"] == "tick"]
    groups = {window: [event for event in ticks if event["time"] > decision - window]
              for window in (10, 30, 60)}
    values: dict[str, float | None] = {}
    for window, events in groups.items():
        ages = [event["age"] for event in events]
        intervals = [right["time"] - left["time"] for left, right in zip(events, events[1:])]
        values[f"event_rate_{window}"] = len(events) / window
        values[f"interarrival_std_{window}"] = statistics.pstdev(intervals) if intervals else None
        values[f"quote_age_mean_{window}"] = statistics.fmean(ages) if ages else None
        values[f"quote_age_p90_{window}"] = percentile90(ages) if ages else None
    values["bad_quote_fraction_30"] = (statistics.fmean(event["bad"] for event in groups[30])
                                         if groups[30] else None)
    values["gap_count_60"] = sum(event["gap"] for event in past)
    values["publisher_drop_count_60"] = sum(event["drops"] for event in past)
    return [values[name] for name in FEATURES]


def session_rows(observations: list[dict], session_id: str, split: str, spec: dict) -> tuple[list[dict], list[float]]:
    disruptions = sorted({event["time"] for event in observations if event["gap"] or event["drops"]})
    onsets = [time for index, time in enumerate(disruptions)
              if index == 0 or time - disruptions[index - 1] > spec["clear_history_seconds"]]
    rows = []
    horizon, clear = spec["horizon_seconds"], spec["clear_history_seconds"]
    for decision in range(spec["lookback_seconds"], spec["session_seconds"] - horizon + 1,
                          spec["decision_stride_seconds"]):
        if any(decision - clear < time <= decision for time in disruptions):
            continue
        rows.append({"session": session_id, "split": split, "decision": decision,
                     "target": int(any(decision < time <= decision + horizon for time in disruptions)),
                     "features": features_at(observations, decision)})
    return rows, onsets


def build_dataset(spec: dict) -> tuple[list[dict], list[dict]]:
    rows, sessions = [], []
    assert tuple(spec["features"]) == FEATURES
    used_seeds: set[int] = set()
    for split, partition in spec["splits"].items():
        for offset in range(partition["count"]):
            seed = partition["first_seed"] + offset
            assert seed not in used_seeds, "session seeds must be disjoint"
            used_seeds.add(seed)
            session_id = f"{split}-{offset:03d}"
            observations = simulate(seed, spec, stress=split == "stress")
            session_data, onsets = session_rows(observations, session_id, split, spec)
            rows.extend(session_data)
            sessions.append({"id": session_id, "split": split, "seed": seed,
                             "seconds": spec["session_seconds"], "onsets": onsets,
                             "observed_ticks": sum(event["kind"] == "tick" for event in observations),
                             "observed_sequence_gap_messages": sum(event["gap"] for event in observations),
                             "observed_publisher_drops": sum(event["drops"] for event in observations),
                             "eligible_decisions": len(session_data)})
    return rows, sessions
