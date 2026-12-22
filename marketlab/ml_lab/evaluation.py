"""Episode-aware alert evaluation with session-level uncertainty."""
from __future__ import annotations

import math

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss


def session_alerts(rows: list[dict], scores: np.ndarray, session: dict, threshold: float,
                   horizon: int = 30, cooldown: int = 60) -> dict:
    eligible_onsets = [onset for onset in session["onsets"]
                       if any(row["decision"] < onset <= row["decision"] + horizon for row in rows)]
    issued, correct, false, recalled, leads = 0, 0, 0, set(), []
    last_alert = -math.inf
    for row, score in zip(rows, scores):
        decision = row["decision"]
        if score < threshold or decision - last_alert < cooldown:
            continue
        last_alert, issued = decision, issued + 1
        matched = [index for index, onset in enumerate(eligible_onsets) if decision < onset <= decision + horizon]
        if matched:
            correct += 1
            recalled.update(matched)
            leads.append(min(eligible_onsets[index] - decision for index in matched))
        else:
            false += 1
    return {"alerts": issued, "correct_alerts": correct, "false_alerts": false,
            "eligible_onsets": len(eligible_onsets), "recalled_onsets": len(recalled),
            "lead_seconds": leads, "hours": session["seconds"] / 3600}


def partition(rows: list[dict], scores: np.ndarray, sessions: list[dict]) -> list[tuple]:
    grouped = {session["id"]: ([], []) for session in sessions}
    for row, score in zip(rows, scores):
        grouped[row["session"]][0].append(row)
        grouped[row["session"]][1].append(float(score))
    return [(session, grouped[session["id"]][0], np.asarray(grouped[session["id"]][1])) for session in sessions]


def alert_totals(summaries: list[dict]) -> dict:
    totals = {key: sum(summary[key] for summary in summaries)
              for key in ("alerts", "correct_alerts", "false_alerts", "eligible_onsets", "recalled_onsets", "hours")}
    leads = [lead for summary in summaries for lead in summary["lead_seconds"]]
    return {"false_alerts_per_session_hour": totals["false_alerts"] / totals["hours"] if totals["hours"] else None,
            "eligible_episode_onset_recall": totals["recalled_onsets"] / totals["eligible_onsets"] if totals["eligible_onsets"] else None,
            "alert_precision": totals["correct_alerts"] / totals["alerts"] if totals["alerts"] else None,
            "median_correct_alert_lead_seconds": float(np.median(leads)) if leads else None,
            "counts": totals}


def choose_threshold(rows: list[dict], scores: np.ndarray, sessions: list[dict]) -> float:
    groups = partition(rows, scores, sessions)
    best_key, best_threshold = (-1.0, -math.inf, -math.inf), 1.000000001
    for threshold in np.append(np.unique(scores), 1.000000001):
        metrics = alert_totals([session_alerts(group_rows, group_scores, session, float(threshold))
                                for session, group_rows, group_scores in groups])
        false_rate = metrics["false_alerts_per_session_hour"]
        recall = metrics["eligible_episode_onset_recall"]
        if false_rate <= 6:
            key = (recall if recall is not None else 0.0, -false_rate, float(threshold))
            if key > best_key:
                best_key, best_threshold = key, float(threshold)
    return best_threshold


def score_rows(targets: np.ndarray, scores: np.ndarray) -> dict:
    if not len(targets):
        return {"average_precision": None, "prevalence": None, "brier_score": None}
    return {"average_precision": float(average_precision_score(targets, scores)) if targets.sum() else None,
            "prevalence": float(targets.mean()), "brier_score": float(brier_score_loss(targets, scores))}


def evaluate(rows: list[dict], scores: np.ndarray, sessions: list[dict], threshold: float, spec: dict) -> dict:
    targets = np.asarray([row["target"] for row in rows])
    groups = partition(rows, scores, sessions)
    summaries = [session_alerts(group_rows, group_scores, session, threshold)
                 for session, group_rows, group_scores in groups]
    metrics = score_rows(targets, scores) | alert_totals(summaries)
    metrics["decision_count"] = len(rows)
    metrics["positive_decisions"] = int(targets.sum())
    metrics["session_count"] = len(sessions)
    metrics["all_episode_onsets"] = sum(len(session["onsets"]) for session in sessions)
    metrics["eligible_decision_exposure_seconds"] = len(rows) * spec["decision_stride_seconds"]
    metrics["full_session_exposure_seconds"] = sum(session["seconds"] for session in sessions)
    bootstrap_values = {name: [] for name in spec["metrics"]}
    rng = np.random.default_rng(spec["uncertainty"]["seed"])
    for _ in range(spec["uncertainty"]["replicates"]):
        indices = rng.integers(0, len(groups), size=len(groups))
        sample_targets = np.asarray([row["target"] for index in indices for row in groups[index][1]])
        sample_scores = np.asarray([score for index in indices for score in groups[index][2]])
        result = score_rows(sample_targets, sample_scores) | alert_totals([summaries[index] for index in indices])
        for name in bootstrap_values:
            if result[name] is not None:
                bootstrap_values[name].append(result[name])
    metrics["confidence_intervals_95"] = {
        name: {"low": float(np.percentile(values, 2.5)) if values else None,
               "high": float(np.percentile(values, 97.5)) if values else None,
               "defined_resamples": len(values),
               "undefined_resamples": spec["uncertainty"]["replicates"] - len(values)}
        for name, values in bootstrap_values.items()}
    return metrics
