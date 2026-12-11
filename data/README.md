# Included datasets

## CAISO solar interconnection queue records

`apps/web/public/data/caiso-solar-queue.json` contains 1,341 real project rows filtered from the Berkeley Lab `03. Complete Queue Data` sheet. It includes CAISO generation requests whose standardized technology is Solar or Solar+Battery. The displayed observation date is December 31, 2025; queue status is not live.

The payload preserves every original workbook field per included row under `original_values`, and adds normalized values in separate fields. The workbook does not provide storage energy capacity; normalized `storage_energy_capacity_mwh` is null for every row. Its `mw_2`/`mw_3` values are not filled with imputed battery power by this extraction; available storage power is retained only when the source explicitly lists a Battery resource type.

**Attribution:** Lawrence Berkeley National Laboratory and GridTracker, *Queued Up: 2026 Edition: Characteristics of Power Plants Seeking Transmission Interconnection as of the End of 2025*. Dataset license: CC BY 4.0. [Publication and workbook](https://emp.lbl.gov/publications/queued-2026-edition-characteristics).

The upstream XLSX is not bundled. Recreate this extraction from the publisher's workbook with:

```sh
cd services/replay-engine
uv run gridflex ingest-queues --workbook /path/to/lbnl_ix_queue_data_file_thru2025.xlsx
```

The manifest embedded in the JSON records source URL, extraction date, workbook SHA-256, parser sheet, codebook sheet, record count, and attribution.
