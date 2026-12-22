"""Small mechanics checks; never run the frozen benchmark in CI."""
import copy
import json
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")

from marketlab.ml_lab.data import FEATURES, features_at, session_rows, simulate
from marketlab.ml_lab.evaluation import choose_threshold, evaluate, session_alerts
from marketlab.ml_lab.models import fit_preprocessing, predict, transform
from marketlab.ml_lab.__main__ import GENERATED_ARTIFACTS, check_output, run


@pytest.fixture
def spec():
    return json.loads((Path(__file__).parents[1] / "experiments/stream-risk-v1/spec.json").read_text())


def tick(time, age=1.0, gap=0):
    return {"kind": "tick", "time": time, "age": age, "gap": gap, "drops": 0, "bad": False}


def test_future_observations_cannot_change_features_and_endpoints_are_explicit():
    prefix = [tick(0, 999), tick(10, 2), tick(50, 4), tick(60, 6)]
    expected = features_at(prefix, 60)
    assert features_at(prefix + [tick(60.0001, 1e6, 1000)], 60) == expected
    assert expected[FEATURES.index("event_rate_10")] == 0.1  # (50, 60]
    assert expected[FEATURES.index("event_rate_60")] == 3 / 60  # excludes time zero
    assert expected[FEATURES.index("quote_age_mean_10")] == 6
    assert expected[FEATURES.index("quote_age_p90_60")] == pytest.approx(5.6)


def test_eligibility_uses_past_but_target_uses_only_future_boundary(spec):
    observations = [tick(30, gap=1), tick(60), tick(90, gap=1)]
    rows, onsets = session_rows(observations, "unit", "train", spec)
    by_time = {row["decision"]: row for row in rows}
    assert by_time[60]["target"] == 1  # event at t+30 included; event at t-30 excluded
    assert 90 not in by_time  # event at decision time invalidates current eligibility
    assert onsets == [30, 90]


def test_generator_decodes_stats_and_does_not_leak_latent_state(spec):
    tiny = copy.deepcopy(spec)
    tiny["session_seconds"] = 8
    tiny["generator"].update({"base_arrival_rate": 30, "burst_arrival_rate": 30,
                              "normal_capacity_range_inclusive": [1, 1], "pending_buffer_size": 1,
                              "independent_subscriber_loss_probability": 0,
                              "normal_sudden_outage_probability_per_second": 0})
    events = simulate(991, tiny)
    assert events == simulate(991, tiny)
    assert sum(event["drops"] for event in events) > 0
    assert not any(event["gap"] for event in events)  # publisher loss does not imply consumer gap
    assert len([event for event in events if event["kind"] == "stats"]) == 8
    assert all(set(event) <= {"kind", "time", "age", "bad", "gap", "drops"} for event in events)
    assert features_at([], 60)[0] == 0
    assert features_at([], 60)[6] is None


def test_preprocessing_handles_missing_columns_and_is_frozen_after_fit():
    training = np.asarray([[1.0, np.nan], [3.0, np.nan]])
    pre = fit_preprocessing(training)
    frozen = copy.deepcopy(pre)
    assert pre["medians"] == [2, 0]
    transformed = transform(np.asarray([[np.nan, 999]]), pre)
    assert np.all(np.isfinite(transformed))
    assert pre == frozen
    assert transformed.shape == (1, 4)


def test_json_inference_computes_neural_layers_and_logistic_scores():
    values = np.asarray([[1.0], [-1.0]])
    artifact = {"preprocessing": {"medians": [0], "mean": [0, 0], "scale": [1, 1]},
                "models": {"logistic": {"kind": "logistic", "coefficient": [2, 0], "intercept": 0},
                           "mlp": {"kind": "mlp", "weights": [[[1], [0]], [[2]]], "biases": [[0], [0]]}}}
    assert predict(values, artifact, "logistic").tolist() == pytest.approx([0.88079707798, 0.11920292202])
    assert predict(values, artifact, "mlp").tolist() == pytest.approx([0.88079707798, 0.5])


def test_alert_cooldown_resets_per_session_and_counts_incidents_once(spec):
    rows = [{"session": "unit", "decision": t, "target": int(t in (60, 70, 80, 140, 150, 160))}
            for t in range(60, 181, 10)]
    session = {"id": "unit", "onsets": [85, 170], "seconds": 600}
    summary = session_alerts(rows, np.ones(len(rows)), session, 0.5)
    assert summary["alerts"] == 3  # 60, 120, 180
    assert summary["correct_alerts"] == 1
    assert summary["false_alerts"] == 2
    assert summary["eligible_onsets"] == 2
    assert summary["recalled_onsets"] == 1
    assert session_alerts(rows, np.ones(len(rows)), session, 0.5) == summary
    mini = copy.deepcopy(spec)
    mini["uncertainty"]["replicates"] = 4
    result = evaluate(rows, np.ones(len(rows)), [session], 0.5, mini)
    assert result["false_alerts_per_session_hour"] == 12  # full 600s denominator
    assert result["eligible_episode_onset_recall"] == 0.5
    assert result["confidence_intervals_95"]["average_precision"]["defined_resamples"] == 4


def test_undefined_metrics_are_null_and_threshold_can_choose_no_alert(spec):
    rows = [{"session": "unit", "decision": t, "target": 0} for t in (60, 120)]
    sessions = [{"id": "unit", "onsets": [], "seconds": 600}]
    scores = np.ones(2)
    assert choose_threshold(rows, scores, sessions) > 1
    mini = copy.deepcopy(spec)
    mini["uncertainty"]["replicates"] = 3
    result = evaluate(rows, scores, sessions, 1.1, mini)
    assert result["average_precision"] is None
    assert result["alert_precision"] is None
    assert result["eligible_episode_onset_recall"] is None
    assert result["confidence_intervals_95"]["average_precision"]["undefined_resamples"] == 3


def test_all_feature_names_match_frozen_contract_and_splits_do_not_overlap(spec):
    assert list(FEATURES) == spec["features"]
    partitions = [set(range(value["first_seed"], value["first_seed"] + value["count"]))
                  for value in spec["splits"].values()]
    assert sum(map(len, partitions)) == len(set.union(*partitions)) == 96


@pytest.mark.parametrize("artifact", GENERATED_ARTIFACTS)
def test_partial_output_refuses_before_any_generation(tmp_path, artifact):
    output = tmp_path / "output"
    output.mkdir()
    (output / artifact).write_text("partial")
    with pytest.raises(FileExistsError, match="already exists"):
        run(tmp_path, output)
    assert (output / artifact).read_text() == "partial"
    assert len(list(output.iterdir())) == 1


def test_reproduction_cannot_write_canonical_browser_summary(tmp_path):
    canonical = tmp_path / "experiments/stream-risk-v1"
    reproduction = tmp_path / "reproduction"
    assert check_output(tmp_path, canonical, True) is True
    assert check_output(tmp_path, canonical, False) is False
    assert check_output(tmp_path, reproduction, True) is False
