# GridFlex — Non-Firm Connection Backtester

GridFlex compares historical operating cash flow under earlier flexible (non-firm) grid access against the counterfactual of waiting in an interconnection queue for firm export capacity. It is a deterministic, reproducible decision workbench—not a market dashboard or price forecast.

![GridFlex historical replay workbench overview](docs/screenshots/overview.png)

## Why GridFlex

Generator interconnection queues often delay solar and solar-plus-storage projects by years while firm transmission upgrades are built. Earlier non-firm or flexible export agreements let projects generate sooner under tighter export limits, but expose them to additional curtailment and negative-price intervals. GridFlex quantifies that tradeoff using your own timestamped price and generation intervals.

## Key Features

- **CAISO Queue Explorer**: Search and filter 1,341 CAISO standalone-solar and solar-plus-battery queue records extracted from the Lawrence Berkeley National Laboratory _Queued Up: 2026 Edition_ workbook (through December 31, 2025, CC BY 4.0).
- **Four-Case Deterministic Replay**: Computes `immediate_firm`, `immediate_non_firm`, `delayed_firm`, and `non_firm_then_firm` operating cash flows over the exact same interval observations.
- **Curtailment-Recovery Battery Dispatch**: Models co-located storage that charges only from generation otherwise blocked by the active export limit and discharges at or above a user-selected price threshold without using future price observations.
- **Wait-Duration Sensitivity Grid**: Evaluates the non-firm vs. delayed-firm cash-flow advantage across 30-day wait increments within the observed interval window.
- **Audit Trail & CSV Export**: Produces a content-derived `run_id`, coverage and negative-price caveats, and a full interval-by-scenario ledger exportable to CSV.
- **CAISO OASIS Archive Parser**: Normalizes downloaded CAISO OASIS `SingleZip` day-ahead price archives via the `gridflex` CLI.

## Workbench Showcase

| Dark Theme & Cumulative Cash Flow                                              | Wait-Duration Sensitivity & Scenarios                                                      |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| ![Dark theme populated workbench](docs/screenshots/workbench-dark.png)         | ![Wait-duration sensitivity and scenario breakdown](docs/screenshots/wait-sensitivity.png) |
| _Populated replay comparing immediate firm vs. flexible cumulative cash flow._ | _30-day wait-duration sensitivity grid, scenario totals, and coverage caveats._            |

![Scenario assumptions and interval audit ledger](docs/screenshots/interval-ledger.png)
_Scenario and battery configuration panel alongside the 11,520-row interval audit ledger._

## Architecture

- [`apps/web`](apps/web): Next.js 16 (React 19, TypeScript) interactive workbench with dark/light themes, client-side CSV validation (`papaparse`), SVG charts, local run saving, and ledger CSV export.
- [`services/replay-engine`](services/replay-engine): Python 3.12+ FastAPI service (`gridflex.api`), deterministic simulator (`gridflex.simulator`), CAISO OASIS `SingleZip` parser (`gridflex.caiso_oasis`), and Typer CLI (`gridflex.cli`).
- [`data`](data): Dataset manifests and attribution metadata for the bundled CAISO queue snapshot and OASIS test fixture.

## Start Locally

Requirements: Node.js 22+, pnpm 10+, Python 3.12+, and `uv`.

```sh
pnpm install --frozen-lockfile
cd services/replay-engine && uv sync
```

Optionally copy `.env.example` if you customize the replay API URL (defaults to `http://localhost:8000` in the web app):

```sh
cp .env.example apps/web/.env.local
```

In separate terminals from the repository root:

```sh
pnpm engine:api
pnpm dev
```

Open [http://localhost:3000](http://localhost:3000). The replay API listens on [http://127.0.0.1:8000](http://127.0.0.1:8000) and serves interactive OpenAPI docs at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

Alternatively, start both services with Docker Compose:

```sh
docker compose up --build
```

## Input CSV Specification

Required headers:

```csv
timestamp,price_usd_per_mwh,available_generation_mwh
```

- `timestamp`: ISO 8601 timestamp with an explicit UTC offset (normalized to UTC). Rows must be ordered in time after parsing and may not contain duplicate intervals.
- `price_usd_per_mwh`: Settlement price in USD/MWh (negative prices are retained and flagged).
- `available_generation_mwh`: Available generation in MWh (non-negative).
- Optional columns: `duration_hours` (default `1`), `baseline_curtailment_mwh`, and `provenance`. Missing baseline-curtailment observations are explicitly flagged and treated as no observed baseline curtailment for the calculation; this is a modeling assumption, not an observed zero.

Market prices and generation must refer to compatible settlement intervals and nodes. Include `provenance` to identify the source and revision. The application does not automatically acquire or validate the interval data used in a replay.

## Replay Engine & CLI

The Python package lives in [`services/replay-engine`](services/replay-engine). Each run has a content-derived 20-character SHA-256 `run_id` and produces a ledger row per input interval and case.

```sh
cd services/replay-engine

# Replay a scenario JSON file and print the summary + wait sensitivity
uv run gridflex replay-file --scenario scenario.json

# Normalize a downloaded CAISO OASIS SingleZip price archive
uv run gridflex ingest-prices --archive oasis.zip --source-url "<url>" --output prices.json

# Normalize CAISO solar queue records from a local LBNL Queued Up workbook
uv run gridflex ingest-queues --workbook lbnl_ix_queue_data_file_thru2025.xlsx
```

See [docs/methodology.md](docs/methodology.md) for formulas, battery dispatch constraints, and modeling limits.

## Testing & Verification

Run the Python test suite (simulator, CAISO OASIS parser, queue ingestion):

```sh
pnpm engine:test
# or: cd services/replay-engine && uv run pytest
```

Run frontend linting and typechecking:

```sh
pnpm lint
pnpm --dir apps/web exec tsc --noEmit
```

## Project Status

The CAISO queue ingestion and explorer, CAISO OASIS `SingleZip` archive parser, and local replay workflows are available. Wholesale prices, project generation profiles, and curtailment histories are not bundled; a complete validated CAISO end-to-end replay is therefore not yet available. Curtailment, NSRDB and EIA-930 adapters, project-to-node review, weather-derived generation, durable cloud storage, authentication, report packs, and deployment automation are not yet supported. See [docs/project-status.md](docs/project-status.md) for the full capability and limitation summary.

## Sources and Attribution

- Lawrence Berkeley National Laboratory and GridTracker, _Queued Up: 2026 Edition_, project data through the end of 2025, CC BY 4.0. The workbook is not distributed here. [Source page](https://emp.lbl.gov/publications/queued-2026-edition-characteristics).
- CAISO historical data sources are documented in [docs/data-sources.md](docs/data-sources.md).

## Community

- [Contributing](CONTRIBUTING.md)
- [Code of conduct](CODE_OF_CONDUCT.md)
- [Security policy](.github/SECURITY.md)
- [Project status and limitations](docs/project-status.md)

## License & Custom Work

[![Hire me](https://img.shields.io/badge/Open%20to%20work-work%40withrana.com-brightgreen)](mailto:work@withrana.com) [![LinkedIn](https://img.shields.io/badge/LinkedIn-workwithrana-0A66C2?style=flat&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/workwithrana)
[![Upwork](https://img.shields.io/badge/Upwork-Hire%20Me-14A800?style=flat&logo=upwork&logoColor=white)](https://www.upwork.com/freelancers/~01bbcf6edb91a8df5f)
[![Contra](https://img.shields.io/badge/Contra-Hire%20Me-000000?style=flat)](https://contra.com/ranajahanzaib/)

**License:** MIT, see [LICENSE](LICENSE). Free for personal, academic, and commercial use.

**Author:** Rana Jahanzaib

**Need this built for your stack?** Email me what you're working on: work@withrana.com
