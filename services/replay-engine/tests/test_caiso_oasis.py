from datetime import UTC, datetime
from pathlib import Path

import pytest

from gridflex.caiso_oasis import parse_oasis_zip

FIXTURE = Path(__file__).parent / "fixtures" / "caiso_oasis_dam_20240101.zip"


def test_parses_archived_caiso_day_ahead_response() -> None:
    result = parse_oasis_zip(
        FIXTURE.read_bytes(),
        source_url="https://oasis.caiso.com/oasisapi/SingleZip?queryname=PRC_LMP&sample=1",
        retrieved_at=datetime(2026, 12, 9, tzinfo=UTC),
    )

    assert result["source_report"] == "PRC_LMP"
    assert result["market"] == "DAM"
    assert result["interval_seconds"] == 3600
    assert result["record_count"] == 24
    assert result["component_coverage"] == {
        "congestion_usd_per_mwh": 24,
        "energy_usd_per_mwh": 24,
        "loss_usd_per_mwh": 24,
        "lmp_usd_per_mwh": 24,
    }
    assert result["missing_components"] == []
    first = result["records"][0]
    assert first["node_id"] == "LAPLMG1_7_B2"
    assert first["timestamp_utc"] == "2024-01-01T08:00:00+00:00"
    assert first["duration_hours"] == 1
    assert first["lmp_usd_per_mwh"] == pytest.approx(46.28793)


def test_rejects_non_zip_input() -> None:
    with pytest.raises(ValueError, match="valid OASIS ZIP"):
        parse_oasis_zip(b"not a zip", source_url="fixture")
