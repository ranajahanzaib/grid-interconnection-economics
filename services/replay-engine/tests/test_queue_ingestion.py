import json
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook

from gridflex.cli import ingest_queues


def test_queue_ingestion_preserves_source_and_marks_unreported_storage_energy(tmp_path: Path) -> None:
    source = tmp_path / "queue.xlsx"
    output = tmp_path / "queue.json"
    workbook = Workbook()
    sheet = workbook.active
    assert sheet is not None
    sheet.title = "03. Complete Queue Data"
    headers = [
        "q_id", "q_status", "q_date", "prop_date", "on_date", "wd_date", "ia_date",
        "IA_phase_raw", "IA_phase_clean", "county", "state", "fips_code", "poi_name",
        "region", "project_name", "utility", "entity", "developer", "cluster", "service",
        "project_type", "type_1", "type_2", "type_3", "type_clean", "mw_1", "mw_2", "mw_3",
        "q_year", "prop_year",
    ]
    sheet.append(["Workbook title row"])
    sheet.append(headers)
    sheet.append([
        "Q-TEST-1", "active", datetime(2024, 1, 1), datetime(2028, 1, 1), None, None,
        None, "Study", "Cluster Study", "Example", "CA", 6001, "Example POI", "CAISO",
        "Test Solar Hybrid", "Utility", "CAISO", None, None, "ERIS", "Generation",
        "Solar", "Battery", None, "Solar+Battery", 100, 50, None, 2024, 2028,
    ])
    sheet.append([
        "Q-OTHER", "active", datetime(2024, 1, 1), None, None, None, None, None, None,
        "Other", "CA", 6003, "Other POI", "PJM", "Not CAISO", None, "PJM", None, None,
        None, "Generation", "Solar", None, None, "Solar", 20, None, None, 2024, None,
    ])
    workbook.save(source)

    ingest_queues(workbook=source, output=output)

    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["record_count"] == 1
    record = payload["records"][0]
    assert record["generation_capacity_mw"] == 100
    assert record["storage_power_capacity_mw"] == 50
    assert record["storage_energy_capacity_mwh"] is None
    assert record["original_values"]["project_name"] == "Test Solar Hybrid"
    assert record["original_values"]["q_date"].startswith("2024-01-01")
