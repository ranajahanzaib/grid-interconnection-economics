# GridFlex replay methodology

## Purpose and interpretation

The replay evaluates one investment timing question: how historical operating cash flow changes when a project exports under an assumed non-firm limit earlier instead of waiting for firm capacity. It is a counterfactual estimate based on supplied historical observations, not a record of actual project earnings and not a forecast of future prices, generation, queue duration, or curtailment.

All project capacities, agreement fees, battery settings, and missing-data treatments are user assumptions. A measured price does not identify a project's settlement node. An ISO-wide curtailment statistic does not establish that a specific project was curtailed.

## Interval model

For interval `t`, the input includes a UTC timestamp, duration `h`, observed market price `p`, and available generation `G`. Optional observed baseline curtailment is `C`. The replay caps baseline curtailment at generation, leaving `A = max(0, G - C)`. A scenario's available export is `E = export_limit_mw × h`. Direct solar export is `min(A, E)`; the residual is connection-restricted generation.

Without an observed baseline-curtailment value, the replay assumes no baseline curtailment for that interval. It flags the interval and reports the count in the result. This assumption can overstate energy available for export and should be resolved before using the output in an investment-grade analysis.

Energy revenue is `net_export_mwh × observed_price_usd_per_mwh`. Negative prices remain negative and are not removed. Connection fees and battery cycling costs are deducted from gross energy revenue. Capital expenditure, fixed O&M, taxes, ancillary services, and financing are not modeled, so the output is operating cash flow, not project profit or valuation.

## Connection cases

- **Immediate firm:** exports against the assumed firm limit from the first supplied interval.
- **Immediate non-firm:** exports against the user-selected flexible limit.
- **Delayed firm:** no operation before the configured number of days from the first input timestamp, then firm-limit operation.
- **Non-firm then firm:** flexible-limit operation until the configured upgrade day, then firm-limit operation.

The cases assume the project is ready to generate at the first interval. A queue request date is not a construction-ready date. Project-specific readiness and permitting delays are not inferred.

The wait sensitivity compares immediate non-firm cash flow with delayed-firm cash flow over discrete 30-day steps, plus the endpoints, across the supplied history. It does not extrapolate beyond that history. Its first non-firm-favored point is a grid result, not an exact daily break-even. Multiple changes are retained in the sensitivity series.

Discounted operating cash flow uses the configured annual rate and elapsed fractional years from the first interval. The UI currently emphasizes undiscounted differences; discounted comparisons are included in API summaries.

## Battery

The battery charges only from energy blocked by the connection limit. Stored energy increases by charge input times charge efficiency. Discharge energy is constrained by battery MW, available state of charge above initial state, discharge efficiency, and export headroom. A fixed configured price threshold is applied at the interval itself, so no future prices are used. Simultaneous charge and discharge is prevented.

The current release does not support grid charging, shared-inverter constraints, daily cycle limits, degradation, a rolling optimization strategy, or market bids. Battery dispatch is a deterministic curtailment-recovery rule, not an optimized dispatch claim. Initial state of charge cannot be monetized by the dispatch loop.

## Reproducibility and source trail

Intervals preserve a provenance string. The replay identifier is a SHA-256 digest prefix over the validated scenario, observations, and engine versioned model payload. Identical payloads produce the same identifier. The ledger includes source-quality flags. Save runs currently stores a small browser-local summary; it is not a durable or multi-user record.

Reproducing a market-data acquisition requires source files, retrieval dates, source revision, timezone conventions, node-mapping evidence, and transformation code alongside the exported ledger. CSV export alone does not contain enough information to reproduce acquisition.

## Important limitations

The queue explorer uses a sourced Berkeley Lab snapshot, and the OASIS adapter parses downloaded CAISO price archives. The replay does not automatically acquire or join these datasets. CAISO curtailment, NSRDB irradiance, and EIA-930 ingestion are not available. Pricing nodes are not resolved to projects, and weather-driven solar generation and project-specific curtailment exposure are not modeled. Input intervals are checked for duplicates, invalid fields, timestamp gaps, and missing baseline-curtailment assumptions. Source-revision resolution, native sub-hour settlement validation, cross-dataset interval alignment, and annualized extrapolation are not available.

Do not use this output as a definitive investment recommendation. A defensible project replay requires validated, time-aligned project generation, node-specific settlement prices, a supported curtailment evidence tier, and reviewed contractual restrictions.
