import test from "node:test";
import assert from "node:assert/strict";
import {
  black76,
  quoteCheck,
  vertical,
  seeded,
  streamVerdict,
} from "../docs/core.mjs";

test("extreme finite prices retain a finite mid", () => {
  const result = quoteCheck(1e308, 1e308, 0);
  assert.equal(result.state, "OBSERVED");
  assert.equal(result.mid, 1e308);
  assert.ok(Number.isFinite(result.mid));
});

test("invalid quote states never manufacture a mid", () => {
  for (const [b, a, age, state] of [
    [null, 2, 0, "MISSING_SIDE"],
    [2, 1, 0, "CROSSED"],
    [1, 2, 3, "STALE"],
    [NaN, 2, 0, "INVALID"],
    [1, 2, -1, "CLOCK_UNKNOWN"],
  ]) {
    assert.deepEqual(quoteCheck(b, a, age), { state, mid: null });
  }
  assert.equal(quoteCheck(1, 2, 0).mid, 1.5);
});
test("mirrored vertical payoffs and strike boundaries", () => {
  for (let s = 25000; s < 27000; s += 10)
    assert.equal(
      vertical(s, 26000, 26200, 65) + vertical(s, 26000, 26200, 65, false),
      0,
    );
  assert.equal(vertical(26065, 26000, 26200, 65), 0);
  assert.equal(vertical(27000, 26000, 26200, 65), 135);
  assert.throws(() => vertical(NaN, 26000, 26200, 65));
});
test("Black-76 parity and independent reference price", () => {
  const c = black76(100, 100, 0.2, 1, true, 0),
    p = black76(100, 100, 0.2, 1, false, 0);
  // Analytic F=K, r=0: 100 * (2 Phi(0.1)-1).
  assert.ok(Math.abs(c - 7.9655674554) < 0.00003);
  assert.ok(Math.abs(c - p) < 1e-9);
  const forward = 25032,
    strike = 25000,
    t = 7 / 365,
    rate = 0.065;
  assert.ok(
    Math.abs(
      black76(forward, strike, 0.16, t, true) -
        black76(forward, strike, 0.16, t, false) -
        (forward - strike) * Math.exp(-rate * t),
    ) < 1e-8,
  );
  assert.throws(() => black76(0, 100, 0.2, 1, true));
});
test("same seed gives same synthetic path", () => {
  const a = seeded(42),
    b = seeded(42);
  for (let i = 0; i < 100; i++) assert.equal(a(), b());
});
test("ring drops degrade even without a sequence gap", () => {
  assert.equal(streamVerdict(0, 3), "DEGRADED");
  assert.equal(streamVerdict(2, 0), "DEGRADED");
  assert.equal(streamVerdict(0, 0, true), "WAITING");
});
