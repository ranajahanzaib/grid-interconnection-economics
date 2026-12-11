# Data source acquisition and coverage

## LBNL Queued Up 2026

The project-level workbook contains queue records and an embedded data dictionary through the end of 2025. The publisher identifies the data as CC BY 4.0 and requests attribution to Lawrence Berkeley National Laboratory and GridTracker. Queue status is an end-of-2025 snapshot, not live status. See the [publication and data file](https://emp.lbl.gov/publications/queued-2026-edition-characteristics).

The `03. Complete Queue Data` sheet contains 38,202 records, and the `04. Data Codebook` documents the fields. The CLI filters `region == CAISO`, `project_type == Generation`, and standardized `type_clean` values of `Solar` or `Solar+Battery`. Extracted records preserve the original workbook fields and checksum. Storage energy capacity remains null because the source does not supply it. The included queue snapshot contains 1,341 records and is dated December 31, 2025.

## CAISO prices

The [CAISO OASIS portal](https://oasis.caiso.com/) and [OASIS bulk data](https://oasis-bulk.caiso.com/) provide node-specific day-ahead and real-time price components. The adapter preserves native interval resolution. Congestion components are not measurements of curtailment, and EIA-930 is not a nodal price source.

The replay-engine `gridflex ingest-prices` command parses a downloaded OASIS `SingleZip` archive, preserves node identifiers and UTC interval start/end values, and records the archive SHA-256. An archived day-ahead response is used as an integration fixture. The adapter normalizes supplied archives. Automatic and resumable downloads, project-node validation, interval aggregation, and verified real-time coverage are not supported.

## CAISO production and curtailment

[CAISO's [production and curtailment library](https://www.caiso.com/library/production-curtailments-data) states that the historical comprehensive report ended on June 1, 2025 and that newer curtailment reporting is in daily renewables reports. The reporting transition and category definitions matter when comparing records. ISO-wide observations cannot be attributed to an individual project.

## Weather generation inputs

The [NSRDB documentation](https://developer.nlr.gov/docs/solar/nsrdb/) and [NSRDB AWS registry](https://registry.opendata.aws/nrel-pds-nsrdb/) describe available weather data. Verify year and location coverage before use. A typical meteorological year is not a substitute for historical weather in a historical replay unless the scenario labels it explicitly.

## EIA-930

The [EIA Open Data API](https://www.eia.gov/opendata/) and [930 content guide](https://www.eia.gov/electricity/930-content/about.html) describe balancing-area generation, demand, and interchange data. EIA-930 does not provide nodal wholesale prices. No EIA adapter is currently available.

## Implemented coverage

The `gridflex ingest-queues` CLI extracts the LBNL workbook fields used by the queue explorer. CAISO OASIS price archive parsing is available as described above. Curtailment, irradiance, and EIA-930 adapters are not available. The replay endpoint accepts user-supplied CSV inputs and reports their file label and per-interval provenance; it does not verify the authority of a source, project-node mapping, generation model, or revision. See [methodology](methodology.md).

No broader market price, curtailment, irradiance, or EIA-930 dataset is bundled. See [project status](project-status.md) for supported workflows and data limitations.
