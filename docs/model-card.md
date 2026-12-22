# Model card: synthetic stream-risk v1

## Intended use

A reproducible educational experiment in structured-data ML evaluation. Predict whether a new observable stream disruption occurs in the next 30 seconds using only past observable telemetry. This is not price prediction, a trading signal, an operational deployment or evidence of real-feed performance.

## Data and information boundary

96 independently seeded ten-minute simulations: 48 training, 16 validation, 16 test and 16 prescribed stress sessions. The frozen method and seed ranges precede data generation. Overlapping decision windows remain in whole-session partitions. Each feature uses observations available at its decision time; model inputs exclude future counters, seed, session ID, hidden queue state and latent burst state.

There are 2,154 eligible decisions: 1,105 training, 431 validation, 380 ordinary test and 238 stress. Disrupted recent windows are excluded by a fixed onset eligibility rule, so these are not all possible decision times. Source: [full recorded results](../experiments/stream-risk-v1/results.json).

## Models and fitting

The fixed comparisons are training prevalence, a simple age rule, regularised logistic regression, a two-hidden-layer `(32,16)` ReLU MLP and a shuffled-training-label logistic control. Fifteen features plus fifteen missing indicators form the 30-dimensional learned-model input. Imputation and scaling are training-only. The MLP uses Adam on CPU with a fixed 300-iteration cap and no random row-level validation split. There was no hyperparameter search.

Every alert threshold was selected using validation sessions before test or stress scores were evaluated. The constraint was no more than six false alerts per full session-hour on validation. Full session-hours include warm-up and periods without eligible decisions; raw episode, alert and coverage accounting is retained in the report.

## Ordinary-holdout results — synthetic data only

AP is higher-is-better; Brier score is lower-is-better. Onset recall deduplicates incidents and a 60-second cooldown limits repeated alerts.

| Model/control | AP | Brier | Eligible onset recall | False alerts/hour |
|---|---:|---:|---:|---:|
| Training prevalence | 0.421 | 0.246 | 0.000 | 0.000 |
| Fixed age rule | 0.495 | 0.321 | 0.279 | 5.625 |
| Logistic regression | 0.456 | 0.252 | 0.206 | 5.250 |
| MLP (32,16) | 0.450 | 0.287 | 0.206 | 5.625 |
| Shuffled-label control | 0.408 | 0.251 | 0.132 | 4.875 |

These point estimates have broad, overlapping whole-session bootstrap intervals; they do not establish superiority. The MLP did not outperform the age rule or logistic model on test AP. Constant training prevalence gave a lower test Brier score than either learned model. A more complex network was not automatically a better choice.

## Prescribed-stress results — synthetic data only

The 16 prescribed stress sessions use lower capacity, more frequent bursts and more abrupt failures (simulator distribution shift, not real-world robustness). Thresholds are the frozen validation-selected ones; nothing was re-tuned.

| Model/control | AP | Brier | Eligible onset recall | False alerts/hour |
|---|---:|---:|---:|---:|
| Training prevalence | 0.580 | 0.257 | 0.000 | 0.000 |
| Fixed age rule | 0.633 | 0.392 | 0.407 | 7.875 |
| Logistic regression | 0.608 | 0.275 | 0.305 | 5.625 |
| MLP (32,16) | 0.652 | 0.283 | 0.356 | 2.250 |
| Shuffled-label control | 0.628 | 0.258 | 0.254 | 3.750 |

On stress the MLP had the highest point AP and, among the models that raise alerts, the fewest false alerts, while constant prevalence still had the best Brier score. The shuffled-label control also ranked above prevalence on stress, and the age rule broke the six-alerts-per-hour budget. Intervals are wide; neither result is a superiority claim.

## Failures and limitations retained

- MLP optimisation reached the 300-iteration cap without convergence; the warning is preserved. The cap was not increased after observing holdouts.
- All learned models had worse test/stress Brier scores than the constant training-prevalence baseline.
- The age rule exceeded the validation-selected false-alert budget under stress: 7.875/hour. Stress thresholds were not retuned.
- Shuffled-logistic stress AP was about 0.628, above stress prevalence about 0.580. This control was not uniformly uninformative; broad intervals, finite samples and simulator shift limit any skill interpretation. Its results were not hidden or regenerated.
- scikit-learn's logistic `C` deprecation warnings are retained. Exact runtime versions are recorded and a locked requirements file is supplied.
- The simulator is deliberately artificial and uses generated pressure/burst dynamics. Its performance cannot establish finance-domain or real-feed generalisation.
- Only 16 sessions form each held-out partition. Overlapping windows are correlated; bootstrap units are sessions, not rows.

## Reproduction and provenance

The run used source commit `a52180c5ee297e1411d92db321fc7aac4493016d` and the frozen spec hash recorded in the manifest. The experiment was executed once; source and artifact hashes are public. Fitted weights, missing-value medians, scaling, class mapping, thresholds and all held-out predictions are transparent JSON/CSV. No pickle is distributed. Exported JSON inference matched the fitted estimators on every split.

The environment lists installed distribution metadata for `nifty-market-lab` as 1.0.0, while the run imported the reviewed source checkout at the commit above (whose pyproject version is 1.1.0). This stale installed metadata is disclosed; commit and per-file source hashes identify the code actually executed. No results were rerun to change metadata.

From a source checkout, install the optional lab dependencies. The benchmark spec/artifacts live in the repository, not the core wheel:

```bash
python -m pip install -r experiments/stream-risk-v1/requirements.txt
python -m marketlab.ml_lab --output artifacts/reproduction --no-docs
python scripts/check_ml_artifacts.py
```

Use a new empty output directory for a reproduction. Existing canonical and partial artifacts are protected. Floating-point/platform/library differences can change refitted weights; compare schema, controls and numeric tolerances, rather than claiming bit-identical refits across machines. The standard-library integrity command verifies stored artifact/source hashes and independently recomputes AP, Brier and prevalence from saved predictions without retraining.

Implementation references: [scikit-learn MLPClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPClassifier.html), [cross-validation guidance](https://scikit-learn.org/stable/modules/cross_validation.html). The application is a small neural classifier, not an LLM, GPU-training system or production MLOps service.
