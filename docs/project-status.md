# Project status

GridFlex is an early-stage, locally runnable decision-support application. It includes a CAISO queue snapshot, a parser for downloaded CAISO OASIS price archives, and a deterministic replay engine for user-supplied interval data.

## Available capabilities

- Browse 1,341 CAISO solar and solar-plus-battery queue records from the Berkeley Lab Queued Up 2026 snapshot, observed through December 31, 2025.
- Parse a downloaded CAISO OASIS SingleZip archive into node-specific LMP, energy, congestion, and loss components with source timestamps and archive checksum.
- Replay supplied interval data across immediate firm, immediate non-firm, delayed firm, and non-firm-then-firm cases.
- Inspect an interval ledger, wait-duration sensitivity, basic battery curtailment recovery, and CSV exports.
- Run the Next.js application and Python replay API locally.

## Not yet supported

- Automatic acquisition and resumable OASIS downloads, or verified real-time price ingestion.
- Settlement-node mapping for queue projects.
- CAISO curtailment, NSRDB solar weather, or EIA-930 adapters.
- Weather-derived project generation or a validated project-level end-to-end historical replay.
- Durable saved projects and scenarios, asynchronous jobs, authentication, Cloudflare services, and decision-pack reports.

The bundled OASIS fixture covers one day at one node and verifies parsing only. It is not linked to a queue project. The queue snapshot is historical and does not represent live queue status. A complete project-specific replay requires compatible project generation, settlement-node prices, and curtailment inputs with reviewed provenance.

