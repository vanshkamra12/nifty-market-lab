"""Fixed CPU estimators and transparent JSON inference (never pickle)."""
from __future__ import annotations

import warnings

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier


def matrix(rows: list[dict]) -> np.ndarray:
    return np.asarray([[float("nan") if value is None else value for value in row["features"]]
                       for row in rows], dtype=float)


def fit_preprocessing(values: np.ndarray) -> dict:
    medians = [float(np.median(column[np.isfinite(column)])) if np.any(np.isfinite(column)) else 0.0
               for column in values.T]
    missing = ~np.isfinite(values)
    imputed = np.where(missing, np.asarray(medians), values)
    expanded = np.concatenate((imputed, missing.astype(float)), axis=1)
    mean, scale = expanded.mean(axis=0), expanded.std(axis=0)
    scale[scale == 0] = 1.0
    return {"medians": medians, "mean": mean.tolist(), "scale": scale.tolist(),
            "missing_indicators": "one per original feature, appended in feature order"}


def transform(values: np.ndarray, preprocessing: dict) -> np.ndarray:
    missing = ~np.isfinite(values)
    imputed = np.where(missing, np.asarray(preprocessing["medians"]), values)
    expanded = np.concatenate((imputed, missing.astype(float)), axis=1)
    return (expanded - np.asarray(preprocessing["mean"])) / np.asarray(preprocessing["scale"])


def sigmoid(value: np.ndarray) -> np.ndarray:
    # Clipping only protects numerical overflow at extreme scores.
    return 1.0 / (1.0 + np.exp(-np.clip(value, -700, 700)))


def predict(values: np.ndarray, artifact: dict, name: str) -> np.ndarray:
    model = artifact["models"][name]
    if model["kind"] == "constant":
        return np.full(len(values), model["probability"])
    if model["kind"] == "age_rule":
        return np.clip(np.nan_to_num(values[:, 6], nan=0.0) / 4.0, 0.0, 1.0)
    current = transform(values, artifact["preprocessing"])
    if model["kind"] == "logistic":
        return sigmoid(current @ np.asarray(model["coefficient"]) + model["intercept"])
    if model["kind"] == "mlp":
        for index, (weights, bias) in enumerate(zip(model["weights"], model["biases"])):
            current = current @ np.asarray(weights) + np.asarray(bias)
            current = sigmoid(current) if index == len(model["weights"]) - 1 else np.maximum(0, current)
        return current.ravel()
    raise ValueError(f"unknown model kind: {model['kind']}")


def fit_models(training_rows: list[dict], spec: dict) -> tuple[dict, dict]:
    values = matrix(training_rows)
    targets = np.asarray([row["target"] for row in training_rows])
    if len(np.unique(targets)) != 2:
        raise ValueError("frozen training dataset lacks both classes; report failure, do not regenerate")
    preprocessing = fit_preprocessing(values)
    transformed = transform(values, preprocessing)
    artifact = {"feature_order": spec["features"], "preprocessing": preprocessing,
                "models": {"prevalence": {"kind": "constant", "probability": float(targets.mean())},
                           "age_rule": {"kind": "age_rule", "formula": "clip(quote_age_mean_10 / 4, 0, 1)"}},
                "training_warnings": [], "json_inference_max_absolute_error": {},
                "class_order": [0, 1], "positive_class": 1, "precision": "float64",
                "resolved_estimator_parameters": {}}
    estimators = {}
    for name in ("logistic", "mlp", "shuffled_logistic"):
        if name == "mlp":
            config = dict(spec["models"]["mlp"])
            config["hidden_layer_sizes"] = tuple(config["hidden_layer_sizes"])
            estimator = MLPClassifier(**config)
        else:
            estimator = LogisticRegression(**spec["models"]["logistic"])
        fitted_targets = np.random.default_rng(9081).permutation(targets) if name == "shuffled_logistic" else targets
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            estimator.fit(transformed, fitted_targets)
        artifact["training_warnings"].extend({"model": name, "category": warning.category.__name__,
                                              "message": str(warning.message)} for warning in caught)
        if name == "mlp":
            artifact["models"][name] = {"kind": "mlp", "weights": [layer.tolist() for layer in estimator.coefs_],
                                        "biases": [layer.tolist() for layer in estimator.intercepts_],
                                        "iterations": int(estimator.n_iter_), "training_loss": float(estimator.loss_),
                                        "training_loss_curve": [float(value) for value in estimator.loss_curve_]}
        else:
            artifact["models"][name] = {"kind": "logistic", "coefficient": estimator.coef_[0].tolist(),
                                        "intercept": float(estimator.intercept_[0]),
                                        "iterations": int(estimator.n_iter_[0])}
        difference = float(np.max(np.abs(predict(values, artifact, name) - estimator.predict_proba(transformed)[:, 1])))
        artifact["json_inference_max_absolute_error"][name] = difference
        if difference > 1e-10:
            raise AssertionError("JSON inference does not match fitted estimator")
        artifact["resolved_estimator_parameters"][name] = estimator.get_params()
        estimators[name] = estimator
    return artifact, estimators
