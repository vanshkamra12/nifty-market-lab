import {
  seeded,
  black76,
  quoteCheck,
  vertical,
  streamVerdict,
} from "./core.mjs";
const $ = (id) => document.getElementById(id);
const number = (value) =>
  value === null
    ? "—"
    : value.toLocaleString("en-IN", {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      });
const elapsed = (seconds) =>
  `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
let random,
  spot,
  ticks,
  path,
  gaps,
  drops,
  epoch,
  paused = false,
  waiting = false,
  journal,
  scenario = "healthy";
function log(kind, message) {
  journal.unshift({ time: elapsed(ticks), kind, message });
  journal = journal.slice(0, 6);
  $("journal").innerHTML = journal
    .map(
      (row) =>
        `<div class="journal-row"><time>+${row.time}</time><b>${row.kind}</b><p>${row.message}</p></div>`,
    )
    .join("");
}
function reset() {
  random = seeded(42);
  spot = 25000;
  ticks = 0;
  path = [spot];
  gaps = drops = 0;
  epoch = 1;
  waiting = false;
  journal = [];
  scenario = "healthy";
  $("scenario").value = "healthy";
  log("SYNTHETIC", "Seed 42. Quotes generated locally; no broker connected.");
  log(
    "HELLO",
    "New simulated publisher epoch. Browser simulation is separate from the Python decoder.",
  );
  log(
    "BOUNDARY",
    "No order engine, fills, performance forecast or ML prediction.",
  );
  render();
}
function chart() {
  const minimum = Math.min(...path) - 7,
    maximum = Math.max(...path) + 7;
  const points = path.map((value, index) => [
    (index / Math.max(path.length - 1, 1)) * 710 + 5,
    190 - ((value - minimum) / (maximum - minimum)) * 175,
  ]);
  const d = points
    .map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(2)},${y.toFixed(2)}`)
    .join(" ");
  $("chart-line").setAttribute("d", d);
  $("chart-area").setAttribute("d", `${d} L${points.at(-1)[0]},200 L5,200 Z`);
  $("chart-dot").setAttribute("cx", points.at(-1)[0]);
  $("chart-dot").setAttribute("cy", points.at(-1)[1]);
  $("chart-range").textContent = `${number(minimum)} — ${number(maximum)}`;
}
function render() {
  $("spot").textContent = number(spot);
  $("forward").textContent = number(spot + 32);
  $("spot-change").textContent =
    `${spot >= 25000 ? "+" : ""}${number(spot - 25000)} points from replay start`;
  $("replay-time").textContent = `SIM +${elapsed(ticks)}`;
  $("gap-count").textContent = gaps;
  $("drop-count").textContent = drops;
  $("epoch-count").textContent = epoch;
  const stream = streamVerdict(gaps, drops, waiting);
  $("stream-state").textContent = stream;
  $("stream-state").className =
    `instrument-value ${stream === "OBSERVING" ? "good" : "bad"}`;
  $("stream-detail").textContent = paused
    ? "Replay paused · simulated clock frozen"
    : "In-browser simulation · no network feed";
  const atm = Math.round(spot / 50) * 50;
  let warning = waiting;
  const rows = [];
  for (let strike = atm - 100; strike <= atm + 100; strike += 50) {
    const premium = (call) => black76(spot + 32, strike, 0.16, 7 / 365, call);
    const call = premium(true),
      put = premium(false),
      spread = 0.3 + Math.abs(strike - atm) / 500;
    let cb = Math.max(0.05, call - spread / 2),
      ca = call + spread / 2,
      pb = Math.max(0.05, put - spread / 2),
      pa = put + spread / 2;
    let age = 0.1 + Math.abs(strike - atm) / 1000;
    if (strike === atm && scenario === "missing") ca = null;
    if (strike === atm && scenario === "crossed") [cb, ca] = [ca, cb];
    if (strike === atm && scenario === "stale") age = 3.5;
    if (waiting) cb = ca = pb = pa = null;
    const callState = quoteCheck(cb, ca, age).state,
      putState = quoteCheck(pb, pa, age).state;
    warning ||= callState !== "OBSERVED" || putState !== "OBSERVED";
    rows.push(
      `<tr class="${strike === atm ? "atm" : ""}"><td>${number(cb)}</td><td>${number(ca)}</td><td><span class="state ${callState === "OBSERVED" ? "" : "issue"}">${callState}</span></td><td class="strike">${strike.toLocaleString("en-IN")}</td><td>${number(pb)}</td><td>${number(pa)}</td><td>${age.toFixed(1)}s</td><td><span class="state ${putState === "OBSERVED" ? "" : "issue"}">${putState}</span></td></tr>`,
    );
  }
  $("chain").innerHTML = rows.join("");
  const banner = $("quality-banner");
  banner.classList.toggle("warning", warning || gaps > 0 || drops > 0);
  const message = waiting
    ? "New epoch: previous quotes invalidated. Waiting for the next simulated update."
    : gaps || drops
      ? "Stream integrity is degraded. A normal-looking quote does not clear past gaps or publisher drops. Reset starts a fresh replay."
      : warning
        ? "A quote failed the local check. Missing, stale and crossed observations cannot produce a valid mid."
        : "Local quote checks only. OBSERVED does not mean executable or accepted for research.";
  if (banner.textContent !== message) banner.textContent = message;
  chart();
}
function tick() {
  if (paused) return;
  ticks += 1;
  spot += (random() - 0.5) * 8;
  path.push(spot);
  if (path.length > 180) path.shift();
  if (waiting) {
    waiting = false;
    log(
      "OBSERVED",
      "First generated quote batch in the new epoch. No old quote carried forward.",
    );
  }
  if (ticks % 10 === 0)
    log(
      "CHECKPOINT",
      "Synthetic replay continues. Quote checks are local observations, not trade acceptance.",
    );
  render();
}
$("pause").addEventListener("click", () => {
  paused = !paused;
  $("pause").textContent = paused ? "Resume replay" : "Pause replay";
  render();
});
$("reset").addEventListener("click", reset);
$("scenario").addEventListener("change", (event) => {
  scenario = event.target.value;
  if (scenario === "gap") {
    gaps += 2;
    log(
      "SEQUENCE_GAP",
      "Injected gap width +2. Publisher ring-drop counter is unchanged.",
    );
  } else if (scenario === "drop") {
    drops += 3;
    log(
      "RING_DROP",
      "Injected publisher drops +3. No sequence gap is required.",
    );
  } else if (scenario === "reconnect") {
    epoch += 1;
    waiting = true;
    log(
      "NEW_EPOCH",
      "Prior quote cache invalidated. Waiting for fresh observations.",
    );
  } else
    log(
      scenario === "healthy" ? "OBSERVED" : "QUOTE_ISSUE",
      {
        healthy:
          "Normal quote generation restored. Past integrity counters remain visible.",
        missing: "ATM call ask removed. No valid mid is constructed.",
        crossed: "ATM call bid exceeds ask. No valid mid is constructed.",
        stale:
          "ATM observation age exceeds the illustrative two-second threshold.",
      }[scenario],
    );
  render();
});
function drawPayoff() {
  const premium = Number($("premium").value);
  $("premium-value").textContent = `${premium} points`;
  $("breakeven").textContent = (26000 + premium).toLocaleString("en-IN");
  $("payoff-range").textContent = `−${premium} to +${200 - premium}`;
  for (const [id, bull] of [
    ["bull-path", true],
    ["bear-path", false],
  ]) {
    const d = Array.from({ length: 61 }, (_, i) => {
      const x = 25800 + i * 10,
        y = vertical(x, 26000, 26200, premium, bull);
      return `${i ? "L" : "M"}${48 + (i / 60) * 572},${145 - (y / 200) * 105}`;
    }).join(" ");
    $(id).setAttribute("d", d);
  }
  $("payoff-zero").setAttribute("y1", 145);
  $("payoff-zero").setAttribute("y2", 145);
}
$("premium").addEventListener("input", drawPayoff);
reset();
drawPayoff();
setInterval(tick, 1000);
