# Capabilities and limitations

## What runs

- Python incremental frame decoder, deterministic synthetic replay and quote checks.
- Selected Black–76 model price helpers.
- Static browser simulation, explicit injected faults and before-cost payoff diagrams.
- Synthetic automated tests and CI.

## What does not run

- No live or historical market feed is served by this repository.
- No broker login, order placement, automatic paper trading, live news adapter or cloud backup connection exists here.
- No trained AI/ML model, forecast, alpha score or validated strategy exists here.
- Private study data and full numerical artifacts are not publicly reproducible from this export.

## Financial assumptions

The browser uses a fixed 16% model volatility, an illustrative 6.5% rate and seven calendar days of model time. Forward level is generated spot plus 32 points. These constants are teaching inputs, not current market estimates. Spreads are generated, depth is not modelled, expiry time does not decay during replay, and no exchange calendar or lot size is inferred.

The browser CDF uses an approximation, while Python uses `math.erf`; values need not be bit-identical. Quote states do not establish execution feasibility. The payoff chart uses two call strikes and a freely chosen illustrative net premium; it does not use recorded option fills.

All payoff figures exclude brokerage, taxes, settlement/exercise charges, slippage and margin. Bounded pre-cost payoff is not the same as bounded all-in contractual loss. Nothing shown is a recommendation to enter a position.

## Operational status

This is an independent public demo. Private infrastructure availability is neither required nor claimed. A running demo does not imply that the original recorder, news service, backups or paper-trading platform are healthy or complete.


The extracted Python pricing helpers state, but do not enforce, their finite positive input preconditions. Browser pricing rejects invalid inputs separately. The CLI generates immediate observations with age fixed at zero; stale/clock-unknown demonstrations are available in the browser and unit tests, not that generator.

The scenario dropdown models one active quote fault at a time. Gap, drop and reconnect choices are one-time events; switch to another choice before injecting the same event again. Switching scenarios replaces any active quote fault.
