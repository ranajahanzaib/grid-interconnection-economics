"""Parser for CAISO OASIS SingleZip price responses."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

OASIS_NS = "http://www.caiso.com/soa/OASISReport_v1.xsd"
PRICE_ITEMS = {
    "LMP_PRC": "lmp_usd_per_mwh",
    "LMP_ENE_PRC": "energy_usd_per_mwh",
    "LMP_CONG_PRC": "congestion_usd_per_mwh",
    "LMP_LOSS_PRC": "loss_usd_per_mwh",
}


def parse_oasis_zip(
    source: bytes,
    *,
    source_url: str,
    retrieved_at: datetime | None = None,
) -> dict[str, Any]:
    """Read one OASIS SingleZip archive without extracting untrusted paths."""
    if len(source) > 50_000_000:
        raise ValueError("OASIS archive exceeds the 50 MB input limit")
    try:
        with zipfile.ZipFile(io.BytesIO(source)) as archive:
            members = [item for item in archive.infolist() if not item.is_dir()]
            if len(members) != 1 or members[0].file_size > 100_000_000:
                raise ValueError("Expected one OASIS XML file of at most 100 MB")
            xml = archive.read(members[0])
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Input is not a valid OASIS ZIP archive") from exc

    try:
        root = ElementTree.fromstring(xml)
    except ElementTree.ParseError as exc:
        raise ValueError("OASIS archive does not contain valid XML") from exc
    q = lambda name: f"{{{OASIS_NS}}}{name}"
    reports = root.findall(f".//{q('REPORT_ITEM')}")
    if not reports:
        raise ValueError("OASIS XML does not contain a price report")
    header = reports[0].find(q("REPORT_HEADER"))
    if header is None:
        raise ValueError("OASIS XML is missing its report header")
    report_name = header.findtext(q("REPORT"))
    market = header.findtext(q("MKT_TYPE"))
    resolution_seconds = int(header.findtext(q("SEC_PER_INTERVAL")) or "0")
    if report_name not in {"PRC_LMP", "PRC_INTVL_LMP"}:
        raise ValueError(f"Unsupported OASIS report: {report_name}")
    if resolution_seconds <= 0:
        raise ValueError("OASIS interval duration is missing or invalid")

    values: dict[tuple[str, str], dict[str, Any]] = {}
    component_intervals: dict[str, set[str]] = {}
    for report in reports:
        for item in report.findall(q("REPORT_DATA")):
            data_item = item.findtext(q("DATA_ITEM")) or ""
            field = PRICE_ITEMS.get(data_item)
            if field is None:
                continue
            node = item.findtext(q("RESOURCE_NAME")) or ""
            start = item.findtext(q("INTERVAL_START_GMT")) or ""
            end = item.findtext(q("INTERVAL_END_GMT")) or ""
            raw_value = item.findtext(q("VALUE"))
            if not node or not start or not end or raw_value is None:
                raise ValueError("OASIS price row is missing node, interval, or value")
            try:
                numeric_value = float(raw_value)
                start_utc = datetime.fromisoformat(start).astimezone(UTC)
                end_utc = datetime.fromisoformat(end).astimezone(UTC)
            except (ValueError, OverflowError) as exc:
                raise ValueError("OASIS price row contains an invalid timestamp or value") from exc
            if end_utc <= start_utc or (end_utc - start_utc).total_seconds() != resolution_seconds:
                raise ValueError("OASIS interval boundaries do not match the report resolution")
            key = (node, start_utc.isoformat())
            row = values.setdefault(key, {
                "node_id": node,
                "timestamp_utc": start_utc.isoformat(),
                "interval_end_utc": end_utc.isoformat(),
                "duration_hours": resolution_seconds / 3600,
                "market": market,
            })
            if field in row:
                raise ValueError(f"Duplicate OASIS component {data_item} for {node} at {start}")
            row[field] = numeric_value
            component_intervals.setdefault(data_item, set()).add(start_utc.isoformat())

    if not values:
        raise ValueError("OASIS report contains no supported price observations")
    records = sorted(values.values(), key=lambda row: (row["node_id"], row["timestamp_utc"]))
    missing_components = sorted(
        field for data_item, field in PRICE_ITEMS.items()
        if data_item in component_intervals and any(field not in row for row in records)
    )
    fetched = retrieved_at or datetime.now(UTC)
    return {
        "dataset": "CAISO OASIS historical locational marginal price components",
        "source_url": source_url,
        "retrieved_at": fetched.astimezone(UTC).isoformat(),
        "source_published_at": root.findtext(f".//{q('MessageHeader')}/{q('TimeDate')}"),
        "source_report": report_name,
        "market": market,
        "interval_seconds": resolution_seconds,
        "source_archive_sha256": hashlib.sha256(source).hexdigest(),
        "schema_version": "gridflex.caiso-oasis.v1",
        "record_count": len(records),
        "component_coverage": {
            PRICE_ITEMS[item]: len(intervals) for item, intervals in sorted(component_intervals.items())
        },
        "missing_components": missing_components,
        "records": records,
    }


def write_oasis_json(source_path: Path, output_path: Path, source_url: str) -> dict[str, Any]:
    """Parse and atomically publish normalized price records and provenance."""
    payload = parse_oasis_zip(source_path.read_bytes(), source_url=source_url)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    temporary.replace(output_path)
    return payload
