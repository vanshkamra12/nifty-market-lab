// Pure educational functions. No data requests, broker connection or order path.
export function seeded(seed = 42) {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}
function cdf(x) {
  const abs = Math.abs(x),
    t = 1 / (1 + 0.2316419 * abs);
  const poly =
    t *
    (0.31938153 +
      t *
        (-0.356563782 +
          t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  const upper = (Math.exp((-abs * abs) / 2) / Math.sqrt(2 * Math.PI)) * poly;
  return x >= 0 ? 1 - upper : upper;
}
export function black76(forward, strike, sigma, time, call, rate = 0.065) {
  if (
    ![forward, strike, sigma, time, rate].every(Number.isFinite) ||
    typeof call !== "boolean"
  )
    throw new Error("Invalid pricing input");
  if (
    forward < 1e-6 ||
    forward > 1e9 ||
    strike < 1e-6 ||
    strike > 1e9 ||
    !(sigma === 0 || (sigma >= 1e-6 && sigma <= 5)) ||
    !(time === 0 || (time >= 1e-8 && time <= 30)) ||
    rate < -0.5 ||
    rate > 0.5
  )
    throw new Error("Outside supported numerical domain");
  const discount = Math.exp(-rate * time),
    intrinsic =
      discount * Math.max(call ? forward - strike : strike - forward, 0);
  if (time === 0 || sigma === 0) return intrinsic;
  const vol = sigma * Math.sqrt(time),
    d1 = (Math.log(forward) - Math.log(strike)) / vol + 0.5 * vol,
    d2 = d1 - vol;
  const price =
    discount *
    (call
      ? forward * cdf(d1) - strike * cdf(d2)
      : strike * cdf(-d2) - forward * cdf(-d1));
  return Math.min(
    discount * (call ? forward : strike),
    Math.max(intrinsic, price),
  );
}
export function quoteCheck(bid, ask, age, staleAfter = 2) {
  if (!Number.isFinite(staleAfter) || staleAfter < 0)
    throw new Error("Invalid stale threshold");
  if (!Number.isFinite(age) || age < 0)
    return { state: "CLOCK_UNKNOWN", mid: null };
  if (age > staleAfter) return { state: "STALE", mid: null };
  if (bid === null || ask === null) return { state: "MISSING_SIDE", mid: null };
  if (!Number.isFinite(bid) || !Number.isFinite(ask) || bid <= 0 || ask <= 0)
    return { state: "INVALID", mid: null };
  if (bid > ask) return { state: "CROSSED", mid: null };
  return { state: "OBSERVED", mid: bid + (ask - bid) / 2 };
}
export function vertical(spot, low, high, premium, bull = true) {
  if (
    ![spot, low, high, premium].every(Number.isFinite) ||
    spot < 0 ||
    low <= 0 ||
    high <= low ||
    premium < 0 ||
    premium > high - low
  )
    throw new Error("Invalid spread");
  const payoff = Math.min(Math.max(spot - low, 0), high - low) - premium;
  return bull ? payoff : -payoff;
}
export function streamVerdict(gaps, drops, pending = false) {
  return pending ? "WAITING" : gaps > 0 || drops > 0 ? "DEGRADED" : "OBSERVING";
}
