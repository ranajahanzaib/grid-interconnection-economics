"""CLI entry point for local reproducible replay runs."""

import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated

import typer

from .caiso_oasis import write_oasis_json
from .models import Scenario
from .simulator import replay

app = typer.Typer(no_args_is_help=True, help="GridFlex data and replay commands")

QUEUE_SOURCE_URL = "https://eta-publications.lbl.gov/sites/default/files/2026-05/lbnl_ix_queue_data_file_thru2025.xlsx"
QUEUE_OBSERVATION_DATE = "2025-12-31"


def _json_value(value: object) -> object:
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


@app.command("ingest-queues")
def ingest_queues(
    workbook: Annotated[Path, typer.Option("--workbook", exists=True, readable=True)],
    output: Annotated[Path, typer.Option("--output")] = Path("../../apps/web/public/data/caiso-solar-queue.json"),
) -> None:
    """Normalize CAISO solar queue records from the official LBNL workbook."""
    from openpyxl import load_workbook

    source_digest = hashlib.sha256(workbook.read_bytes()).hexdigest()
    book = load_workbook(workbook, read_only=True, data_only=True)
    if "03. Complete Queue Data" not in book.sheetnames:
        raise typer.BadParameter("Workbook does not contain the expected '03. Complete Queue Data' sheet")
    iterator = book["03. Complete Queue Data"].iter_rows(min_row=2, values_only=True)
    header_row = next(iterator, None)
    if header_row is None:
        raise typer.BadParameter("Queue data sheet is empty")
    headers = [str(value).strip() if value is not None else "" for value in header_row]
    required = {"q_id", "region", "q_status", "state", "county", "poi_name", "project_type", "type_clean", "mw_1", "mw_2", "mw_3", "q_date", "prop_date", "on_date", "wd_date", "ia_date"}
    missing = sorted(required - set(headers))
    if missing:
        raise typer.BadParameter(f"Queue workbook schema is missing expected fields: {', '.join(missing)}")
    records: list[dict[str, object]] = []
    for source_row, values in enumerate(iterator, start=3):
        raw = {name: _json_value(values[index]) for index, name in enumerate(headers) if name and index < len(values)}
        if raw.get("region") != "CAISO" or raw.get("project_type") != "Generation":
            continue
        technology = str(raw.get("type_clean") or "")
        if technology not in {"Solar", "Solar+Battery"}:
            continue
        technologies = [raw.get(f"type_{i}") for i in (1, 2, 3)]
        capacities = [raw.get(f"mw_{i}") for i in (1, 2, 3)]
        generation_capacity = next((capacities[i] for i, kind in enumerate(technologies) if kind == "Solar"), None)
        battery_power = next((capacities[i] for i, kind in enumerate(technologies) if kind == "Battery"), None)
        qid = str(raw.get("q_id") or "")
        identity = f"CAISO:{qid}" if qid and qid.lower() != "not assigned" else f"CAISO:unassigned:{source_row}"
        records.append({
            "record_id": identity,
            "project_name": raw.get("project_name"),
            "queue_id": str(raw.get("q_id") or "unassigned"),
            "status": raw.get("q_status"),
            "region": "CAISO",
            "state": raw.get("state"),
            "county": raw.get("county"),
            "point_of_interconnection": raw.get("poi_name"),
            "technology": technology,
            "generation_capacity_mw": generation_capacity,
            "storage_power_capacity_mw": battery_power,
            "storage_energy_capacity_mwh": None,
            "queue_entry_date": raw.get("q_date"),
            "proposed_online_date": raw.get("prop_date"),
            "actual_online_date": raw.get("on_date"),
            "withdrawal_date": raw.get("wd_date"),
            "interconnection_agreement_date": raw.get("ia_date"),
            "source_row": source_row,
            "original_values": raw,
        })
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "dataset": "LBNL Queued Up 2026 — CAISO solar and solar + battery generation requests",
        "observation_date": QUEUE_OBSERVATION_DATE,
        "retrieved_at": datetime.now(UTC).isoformat(),
        "source_url": QUEUE_SOURCE_URL,
        "retrieved_from_local_workbook": workbook.name,
        "workbook_sha256": source_digest,
        "license": "CC BY 4.0",
        "attribution": "Lawrence Berkeley National Laboratory and GridTracker, Queued Up: 2026 Edition",
        "sheet": "03. Complete Queue Data",
        "codebook_sheet": "04. Data Codebook",
        "record_count": len(records),
        "records": records,
    }
    output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    typer.echo(json.dumps({"output": str(output), "record_count": len(records), "workbook_sha256": source_digest}, indent=2))


@app.command()
def replay_file(scenario: Annotated[Path, typer.Option("--scenario", exists=True, readable=True)]) -> None:
    """Replay a scenario JSON file and print a reproducible summary."""
    payload = json.loads(scenario.read_text(encoding="utf-8"))
    result = replay(Scenario.model_validate(payload))
    typer.echo(json.dumps(result.model_dump(mode="json", exclude={"ledger"}), indent=2))


@app.command("ingest-prices")
def ingest_prices(
    archive: Annotated[Path, typer.Option("--archive", exists=True, readable=True)],
    source_url: Annotated[str, typer.Option("--source-url")],
    output: Annotated[Path, typer.Option("--output")],
) -> None:
    """Normalize a downloaded CAISO OASIS SingleZip price response."""
    try:
        payload = write_oasis_json(archive, output, source_url)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(json.dumps({
        "output": str(output),
        "record_count": payload["record_count"],
        "source_archive_sha256": payload["source_archive_sha256"],
        "missing_components": payload["missing_components"],
    }, indent=2))


if __name__ == "__main__":
    app()
