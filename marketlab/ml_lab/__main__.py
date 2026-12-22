"""Run the frozen synthetic benchmark: python -m marketlab.ml_lab."""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import platform
import resource
import subprocess
import sys
import time
from importlib.metadata import distributions
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .data import FEATURES, build_dataset
from .evaluation import choose_threshold, evaluate
from .models import fit_models, matrix, predict, transform

GENERATED_ARTIFACTS = ("dataset.csv.gz", "sessions.json", "models.json", "predictions.csv.gz",
                       "results.json", "environment.json", "manifest.json")


def check_output(root: Path, output: Path, write_docs: bool) -> bool:
    """Reject partial reruns, and keep reproduction runs away from the summary."""
    for name in GENERATED_ARTIFACTS:
        path = output / name
        if path.exists() or path.is_symlink():
            raise FileExistsError(f"generated artifact already exists: {name}; use a separate output directory to reproduce")
    return write_docs and output.resolve() == (root / "experiments/stream-risk-v1").resolve()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def write_csv_gzip(path: Path, header: list[str], records) -> None:
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(records)
    path.write_bytes(gzip.compress(buffer.getvalue().encode(), mtime=0))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_manifest(root: Path) -> dict:
    paths = sorted((root / "marketlab").rglob("*.py"))
    paths += [root / "tests/test_ml_lab.py", root / "docs/ml-method.md", root / "pyproject.toml"]
    return {str(path.relative_to(root)): sha256(path) for path in paths}


def run(root: Path, output: Path, write_docs: bool = True) -> dict:
    write_docs = check_output(root, output, write_docs)
    spec_path = root / "experiments/stream-risk-v1/spec.json"
    spec = json.loads(spec_path.read_text())
    spec_hash = sha256(spec_path)
    if spec_hash != "d5061fd81ff7617b898f9cde9cac40334d77572ef48cfe73e67ab6dbf750ea1c":
        raise ValueError("frozen specification hash differs; do not silently rerun a changed experiment")
    output.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    rows, sessions = build_dataset(spec)
    split_rows = {name: [row for row in rows if row["split"] == name] for name in spec["splits"]}
    split_sessions = {name: [session for session in sessions if session["split"] == name] for name in spec["splits"]}
    dataset_path, sessions_path = output / "dataset.csv.gz", output / "sessions.json"
    write_csv_gzip(dataset_path, ["session", "split", "decision", "target", *FEATURES],
                   ([row["session"], row["split"], row["decision"], row["target"], *row["features"]] for row in rows))
    sessions_path.write_bytes(json_bytes(sessions))
    with threadpool_limits(limits=1):
        artifact, estimators = fit_models(split_rows["train"], spec)
        validation_values = matrix(split_rows["validation"])
        thresholds = {name: choose_threshold(split_rows["validation"], predict(validation_values, artifact, name),
                                             split_sessions["validation"]) for name in artifact["models"]}
        # Thresholds are now fixed. Only now score and evaluate ordinary/stress holdouts.
        results = {"experiment": spec["id"], "synthetic": True,
                   "claim": "Educational operational-telemetry experiment; not market prediction or validated real-world monitoring",
                   "spec_sha256": spec_hash, "thresholds_selected_on": "validation only",
                   "thresholds": thresholds, "splits": {}, "training_warnings": artifact["training_warnings"],
                   "uncertainty": spec["uncertainty"], "source_sha256": source_manifest(root),
                   "dataset_sha256": sha256(dataset_path), "sessions_sha256": sha256(sessions_path)}
        prediction_records = []
        artifact["json_inference_max_absolute_error_by_split"] = {}
        for split in spec["splits"]:
            values = matrix(split_rows[split])
            probabilities = {name: predict(values, artifact, name) for name in artifact["models"]}
            agreement = {name: float(np.max(np.abs(probabilities[name] - estimator.predict_proba(
                transform(values, artifact["preprocessing"]))[:, 1]))) for name, estimator in estimators.items()}
            if max(agreement.values()) > 1e-10:
                raise AssertionError("JSON inference disagreement on a split")
            artifact["json_inference_max_absolute_error_by_split"][split] = agreement
            prediction_records.extend([split, row["session"], row["decision"], row["target"], name, float(probabilities[name][index])]
                                      for index, row in enumerate(split_rows[split]) for name in probabilities)
            if split != "train":
                results["splits"][split] = {name: evaluate(split_rows[split], scores, split_sessions[split], thresholds[name], spec)
                                             for name, scores in probabilities.items()}
    results["training_decisions"] = len(split_rows["train"])
    results["training_positive_decisions"] = sum(row["target"] for row in split_rows["train"])
    results["json_inference_max_absolute_error_by_split"] = artifact["json_inference_max_absolute_error_by_split"]
    results["runtime_seconds"] = time.perf_counter() - started
    results["peak_process_memory"] = {"maxrss": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                                       "units": "bytes" if sys.platform == "darwin" else "KiB"}
    try:
        revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
    except (subprocess.SubprocessError, OSError):
        revision = None
    results["source_commit"] = revision
    environment = {"python": platform.python_version(), "platform": platform.system(),
                   "architecture": platform.machine(), "os_release": platform.release(),
                   "packages": dict(sorted((distribution.metadata["Name"], distribution.version) for distribution in distributions())),
                   "generator_rng": "Python random.Random MT19937, one independent integer seed per session",
                   "label_shuffle_rng": "NumPy default_rng PCG64 seed 9081",
                   "bootstrap_rng": "NumPy default_rng PCG64 seed 20261215, reset per model/split",
                   "model_rng": "scikit-learn random_state=42", "compute_threads": 1,
                   "floating_precision": "IEEE-754 float64", "class_order": [0, 1],
                   "source_commit": revision, "spec_sha256": spec_hash}
    (output / "models.json").write_bytes(json_bytes(artifact))
    (output / "environment.json").write_bytes(json_bytes(environment))
    write_csv_gzip(output / "predictions.csv.gz", ["split", "session", "decision", "target", "model", "probability"], prediction_records)
    (output / "results.json").write_bytes(json_bytes(results))
    if write_docs:
        (root / "docs/ml-results.json").write_bytes(json_bytes(results))
    generated = [name for name in GENERATED_ARTIFACTS if name != "manifest.json"]
    (output / "manifest.json").write_bytes(json_bytes({"spec_sha256": spec_hash,
        "artifacts": {name: sha256(output / name) for name in generated}, "source_sha256": results["source_sha256"],
        "browser_summary": {"path": "docs/ml-results.json", "sha256": sha256(root / "docs/ml-results.json")} if write_docs else None}))
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Separate directory for reproduction; default is frozen experiment folder")
    parser.add_argument("--no-docs", action="store_true", help="Do not write the browser summary during a reproduction")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    result = run(root, args.output or root / "experiments/stream-risk-v1", write_docs=not args.no_docs)
    print(json.dumps({"experiment": result["experiment"], "synthetic": True, "output": str(args.output or root / "experiments/stream-risk-v1"),
                      "training_warnings": result["training_warnings"], "runtime_seconds": result["runtime_seconds"]}))


if __name__ == "__main__":
    main()
