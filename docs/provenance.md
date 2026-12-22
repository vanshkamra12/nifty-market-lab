# Export provenance

The public repo was prepared on 2026-12-15 from a separately maintained private NIFTY F&O project. It uses a fresh Git history. The private project's credentials, server configuration, datasets, logs, result artifacts and internal discussion records are not included.

`provenance.json` records source-relative paths and SHA-256 hashes for the exported implementations. It contains no private filesystem paths or infrastructure addresses.

| Public file | Origin | Export changes |
| --- | --- | --- |
| `marketlab/reader.py` | `src/paper_stream/reader.py` | Derived decoder; public hardening rejects negative quantities and normalises JSON recursion faults |
| `marketlab/pricing.py` | `src/pricing.py` | Derived price/parity helpers with explicit supported domains, stable log differences and analytic bounds; empirical comparisons, calendars, IV inversion and Greeks omitted |
| `tests/test_reader.py` | `tests/test_paper_stream_reader.py` | Import paths changed to the public package and synthetic wire helper |
| All other files | New public showcase | Synthetic examples, product interface, portable tests and documentation |

The imported decoder tests exercise the public synthetic wire subset, not the omitted production publisher/archive integration. No claim of complete production-code coverage follows from their passing.

The original private project had a wider codebase. Its existence does not imply that every planned feature was implemented, accepted or operational. See the capability table in the README.

## Public synthetic experiment

`experiments/stream-risk-v1/manifest.json` binds the frozen method, source file hashes, feature dataset, session metadata, predictions, transparent model weights and environment. The browser result copy has its own hash. The source commit precedes the single declared evaluation; later product documentation does not imply a repeated or tuned experiment. `scripts/check_ml_artifacts.py` verifies these bindings and independently recomputes saved row metrics. The generated dataset licence and exact dependency versions accompany the artifacts.
