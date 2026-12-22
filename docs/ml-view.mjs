// Only a committed, same-origin synthetic report is loaded. No live prediction.
const labels = {
  prevalence: "Training prevalence",
  age_rule: "Fixed age rule",
  logistic: "Logistic regression",
  mlp: "MLP · 32 / 16 units",
  shuffled_logistic: "Shuffled-label control",
};
const fmt = (value) =>
  Number.isFinite(value) ? value.toFixed(3) : "Unavailable";
const table = document.getElementById("ml-table"),
  partition = document.getElementById("ml-split"),
  status = document.getElementById("ml-status");
let report;
function show() {
  if (!report) return;
  const split = partition.value,
    records = report.splits[split];
  table.replaceChildren();
  for (const [name, label] of Object.entries(labels)) {
    const result = records[name],
      interval = result.confidence_intervals_95.average_precision;
    const row = document.createElement("tr");
    const values = [
      label,
      `${fmt(result.average_precision)} [${fmt(interval.low)}, ${fmt(interval.high)}]`,
      fmt(result.brier_score),
      fmt(result.eligible_episode_onset_recall),
      fmt(result.false_alerts_per_session_hour),
    ];
    for (const [index, value] of values.entries()) {
      const cell = document.createElement("td");
      cell.textContent = value;
      if (index === 4 && result.false_alerts_per_session_hour > 6) {
        // not colour alone: a visible word and a label for screen readers
        cell.classList.add("budget-exceeded");
        cell.textContent = `${value} · over budget`;
        cell.setAttribute("aria-label", `${value} false alerts per hour, over the budget of 6`);
      }
      row.append(cell);
    }
    table.append(row);
  }
  const example = records.prevalence;
  status.textContent = `${example.decision_count} eligible decisions in ${example.session_count} independent synthetic sessions; positive prevalence ${fmt(example.prevalence)}. AP higher / Brier lower is better. Whole-session bootstrap intervals overlap; point-estimate rankings are not proof of superiority. Alert budget was selected on validation only; stress violations remain visible.`;
}
partition.addEventListener("change", show);
fetch("./ml-results.json")
  .then((response) => {
    if (!response.ok) throw new Error("Report unavailable");
    return response.json();
  })
  .then((value) => {
    if (
      value.synthetic !== true ||
      !/^[a-f0-9]{64}$/.test(value.spec_sha256) ||
      !value.splits?.test ||
      !value.splits?.stress
    )
      throw new Error("Unexpected report schema");
    report = value;
    const decisions =
      value.training_decisions +
      Object.values(value.splits).reduce(
        (sum, split) => sum + split.prevalence.decision_count,
        0,
      );
    document.getElementById("ml-accounting").textContent =
      `${decisions.toLocaleString("en-IN")} eligible decisions across 96 generated sessions. Model inputs exclude hidden queue state, future counters and session identifiers.`;
    show();
  })
  .catch(() => {
    status.textContent =
      "Versioned experiment report unavailable. Open the source artifacts to inspect the results; no fallback scores are invented.";
  });
