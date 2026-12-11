from datetime import UTC, datetime

import pytest

from gridflex.models import Interval, Scenario
from gridflex.simulator import replay


def _scenario(**overrides: object) -> Scenario:
    base: dict[str, object] = {
        "project_id": "test-project",
        "source_manifest": "test fixture; synthetic values",
        "export_capacity_mw": 10,
        "non_firm_export_capacity_mw": 5,
        "delayed_connection_days": 365,
        "firm_upgrade_days": 730,
        "intervals": [
            Interval(timestamp=datetime(2025, 1, 1, tzinfo=UTC), price_usd_per_mwh=40, available_generation_mwh=8, provenance="synthetic test fixture"),
            Interval(timestamp=datetime(2025, 1, 1, 1, tzinfo=UTC), price_usd_per_mwh=-20, available_generation_mwh=8, provenance="synthetic test fixture"),
        ],
    }
    base.update(overrides)
    return Scenario.model_validate(base)


def test_exports_never_exceed_non_firm_interval_limit() -> None:
    result = replay(_scenario())
    rows = [row for row in result.ledger if row.scenario == "immediate_non_firm"]
    assert all(row.net_export_mwh <= row.export_limit_mw * row.duration_hours for row in rows)


def test_negative_prices_are_retained_in_ledger() -> None:
    result = replay(_scenario())
    assert any(row.market_price_usd_per_mwh < 0 for row in result.ledger)
    summary = result.summaries["immediate_non_firm"]
    assert summary["negative_price_exports_mwh"] == 5
    assert summary["negative_price_revenue_usd"] == -100


def test_result_is_deterministic() -> None:
    assert replay(_scenario()).run_id == replay(_scenario()).run_id


def test_connection_fee_is_included_in_net_cash_flow() -> None:
    result = replay(_scenario(non_firm_fee_usd_per_mwh=3))
    assert result.summaries["immediate_non_firm"]["net_operating_cash_flow_usd"] == 70


def test_battery_recovers_only_otherwise_curtailed_solar() -> None:
    scenario = _scenario(battery={"power_mw": 2, "energy_mwh": 4, "charge_efficiency": 0.8, "discharge_efficiency": 0.9, "discharge_price_threshold": 100})
    result = replay(scenario)
    rows = [row for row in result.ledger if row.scenario == "immediate_non_firm"]
    first = rows[0]
    assert first.solar_export_mwh + first.battery_charge_mwh + first.additional_connection_curtailed_mwh == 8
    assert first.battery_charge_mwh == 2
    assert first.battery_soc_mwh == pytest.approx(1.6)
    assert all(row.battery_discharge_mwh == 0 for row in rows)
    assert all(0 <= row.battery_soc_mwh <= 4 for row in rows)


def test_initial_battery_energy_is_not_monetized() -> None:
    scenario = _scenario(battery={"power_mw": 4, "energy_mwh": 4, "initial_soc_mwh": 2, "discharge_price_threshold": -50})
    result = replay(scenario)
    rows = [row for row in result.ledger if row.scenario == "immediate_non_firm"]
    assert all(row.battery_discharge_mwh == 0 for row in rows)
    assert all(row.battery_soc_mwh >= 2 for row in rows)


def test_missing_baseline_curtailment_is_reported() -> None:
    result = replay(_scenario())
    assert any("no baseline curtailment observation" in warning for warning in result.coverage_warnings)


def test_naive_timestamps_are_rejected() -> None:
    with pytest.raises(ValueError, match="timezone offset"):
        Interval(timestamp=datetime(2025, 1, 1), price_usd_per_mwh=1, available_generation_mwh=1, provenance="test fixture")
