"""Deterministic interval replay and connection-wait economics."""

import hashlib
import json

from . import ENGINE_VERSION
from .models import LedgerRow, ReplayResult, Scenario


def _simulate_one(
    scenario: Scenario,
    name: str,
    mode: str,
    retain_ledger: bool = True,
) -> tuple[dict[str, float], list[LedgerRow]]:
    battery = scenario.battery
    soc = battery.initial_soc_mwh
    initial_soc = soc
    gross = 0.0
    imports = 0.0
    cycling = 0.0
    agreement_fees = 0.0
    discounted = 0.0
    baseline_curtailment_total = 0.0
    connection_curtailment_total = 0.0
    battery_charge_total = 0.0
    battery_discharge_total = 0.0
    negative_price_intervals = 0
    negative_price_exports = 0.0
    negative_price_revenue = 0.0
    ledger: list[LedgerRow] = []
    first_time = scenario.intervals[0].timestamp
    connection_day = (
        scenario.delayed_connection_days if mode == "delayed" else 0
    )

    for row in scenario.intervals:
        elapsed_days = (row.timestamp - first_time).total_seconds() / 86400
        connected = elapsed_days >= connection_day
        upgraded = mode == "upgrade" and elapsed_days >= scenario.firm_upgrade_days
        limit_mw = (
            scenario.export_capacity_mw
            if mode == "firm" or upgraded
            else scenario.non_firm_export_capacity_mw
        )
        if not connected:
            limit_mw = 0

        gross_generation = row.available_generation_mwh
        baseline_observation = row.baseline_curtailment_mwh
        baseline_curtailment = min(baseline_observation or 0.0, gross_generation)
        available = gross_generation - baseline_curtailment
        export_limit = limit_mw * row.duration_hours
        direct_export = min(available, export_limit)
        extra_curtailed = max(0.0, available - direct_export)
        remaining_export_room = max(0.0, export_limit - direct_export)

        # Battery only charges with renewable energy that would otherwise be
        # restricted. It discharges when the observed price meets a fixed,
        # user-selected threshold; no future price observations are consulted.
        charge_input = min(
            extra_curtailed,
            battery.power_mw * row.duration_hours,
            max(0.0, (battery.energy_mwh - soc) / battery.charge_efficiency),
        )
        if mode == "delayed" and not connected:
            charge_input = 0.0
        soc += charge_input * battery.charge_efficiency
        extra_curtailed -= charge_input

        discharge_output = 0.0
        if row.price_usd_per_mwh >= battery.discharge_price_threshold and connected:
            discharge_output = min(
                battery.power_mw * row.duration_hours,
                max(0.0, soc - initial_soc) * battery.discharge_efficiency,
                remaining_export_room,
            )
            soc -= discharge_output / battery.discharge_efficiency

        net_export = direct_export + discharge_output
        price_revenue = net_export * row.price_usd_per_mwh
        fee_rate = (
            scenario.firm_fee_usd_per_mwh if mode == "firm" or upgraded
            else scenario.non_firm_fee_usd_per_mwh
        )
        fee = net_export * fee_rate
        import_cost = 0.0
        cycle_cost = (charge_input + discharge_output) * battery.cycling_cost_usd_per_mwh
        net_cash = price_revenue - fee - import_cost - cycle_cost
        gross += price_revenue
        imports += import_cost
        cycling += cycle_cost
        agreement_fees += fee
        baseline_curtailment_total += baseline_curtailment
        connection_curtailment_total += extra_curtailed
        battery_charge_total += charge_input
        battery_discharge_total += discharge_output
        if row.price_usd_per_mwh < 0:
            negative_price_intervals += 1
            negative_price_exports += net_export
            negative_price_revenue += price_revenue
        elapsed_years = (row.timestamp - first_time).total_seconds() / (365.25 * 86400)
        discounted += net_cash / ((1 + scenario.discount_rate_annual) ** elapsed_years)
        losses = charge_input * (1 - battery.charge_efficiency) + (
            discharge_output * (1 / battery.discharge_efficiency - 1)
        )
        flags = ["historical input; modeled project allocation"]
        if baseline_observation is None:
            flags.append("baseline curtailment observation missing; none assumed for this calculation")
        if baseline_curtailment == 0 and (baseline_observation or 0.0) > 0:
            flags.append("baseline curtailment capped at available generation")
        if row.price_usd_per_mwh < 0:
            flags.append("negative settlement price")
        if retain_ledger:
            ledger.append(
                LedgerRow(
                    timestamp=row.timestamp,
                    duration_hours=row.duration_hours,
                    scenario=name,
                    market_price_usd_per_mwh=row.price_usd_per_mwh,
                    available_generation_mwh=gross_generation,
                    baseline_curtailed_mwh=baseline_curtailment,
                    additional_connection_curtailed_mwh=extra_curtailed,
                    solar_export_mwh=direct_export,
                    battery_charge_mwh=charge_input,
                    battery_discharge_mwh=discharge_output,
                    battery_soc_mwh=soc,
                    battery_losses_mwh=losses,
                    net_export_mwh=net_export,
                    export_limit_mw=limit_mw,
                    gross_energy_revenue_usd=price_revenue,
                    grid_import_cost_usd=import_cost,
                    cycling_cost_usd=cycle_cost,
                    net_operating_cash_flow_usd=net_cash,
                    source_quality_flags=flags,
                )
            )
    # Charge and discharge decisions preserve SOC within bounds and never
    # use initially supplied energy as a free source of incremental value.
    return {
        "gross_energy_revenue_usd": gross,
        "grid_import_cost_usd": imports,
        "battery_cycling_cost_usd": cycling,
        "connection_fees_usd": agreement_fees,
        "baseline_curtailed_energy_mwh": baseline_curtailment_total,
        "additional_connection_curtailed_energy_mwh": connection_curtailment_total,
        "battery_charge_input_mwh": battery_charge_total,
        "battery_discharge_output_mwh": battery_discharge_total,
        "negative_price_interval_count": float(negative_price_intervals),
        "negative_price_exports_mwh": negative_price_exports,
        "negative_price_revenue_usd": negative_price_revenue,
        "net_operating_cash_flow_usd": gross - imports - cycling - agreement_fees,
        "discounted_net_operating_cash_flow_usd": discounted,
        "ending_soc_mwh": soc,
        "initial_soc_mwh": initial_soc,
    }, ledger


def replay(scenario: Scenario) -> ReplayResult:
    definitions = {
        "immediate_firm": "firm",
        "immediate_non_firm": "non_firm",
        "delayed_firm": "delayed",
        "non_firm_then_firm": "upgrade",
    }
    summaries: dict[str, dict[str, float]] = {}
    all_ledger: list[LedgerRow] = []
    for name, mode in definitions.items():
        summary, rows = _simulate_one(scenario, name, mode)
        summaries[name] = summary
        all_ledger.extend(rows)

    waits: list[dict[str, float | int | bool]] = []
    max_days = max(
        0,
        int((scenario.intervals[-1].timestamp - scenario.intervals[0].timestamp).total_seconds() // 86400),
    )
    days_to_check = sorted({0, max_days, *range(0, max_days + 1, 30)})
    nonfirm = summaries["immediate_non_firm"]["net_operating_cash_flow_usd"]
    for days in days_to_check:
        # Re-run with this candidate wait; candidate wait is input to the model.
        modified = scenario.model_copy(update={"delayed_connection_days": days})
        delayed, _ = _simulate_one(modified, "delayed_firm", "delayed", False)
        advantage = nonfirm - delayed["net_operating_cash_flow_usd"]
        discounted_advantage = summaries["immediate_non_firm"]["discounted_net_operating_cash_flow_usd"] - delayed["discounted_net_operating_cash_flow_usd"]
        waits.append({"wait_days": days, "non_firm_advantage_usd": advantage, "discounted_non_firm_advantage_usd": discounted_advantage, "non_firm_favored": advantage > 0})

    canonical = scenario.model_dump(mode="json")
    run_id = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()[:20]
    negative_rows = sum(row.price_usd_per_mwh < 0 for row in scenario.intervals)
    warnings = [
        "Counterfactual replay; not a record of actual project earnings.",
        "Curtailment inputs are supplied observations or assumptions and are not inferred from prices.",
        "Discounting, capital costs, taxes, and ancillary-service revenue are not included in this replay.",
    ]
    if negative_rows:
        warnings.append(f"{negative_rows} input intervals have negative observed settlement prices.")
    missing_curtailment = sum(row.baseline_curtailment_mwh is None for row in scenario.intervals)
    if missing_curtailment:
        warnings.append(f"{missing_curtailment} intervals have no baseline curtailment observation; the replay assumes none in those intervals and flags each ledger row.")
    gaps = 0
    for previous, current in zip(scenario.intervals, scenario.intervals[1:]):
        delta_hours = (current.timestamp - previous.timestamp).total_seconds() / 3600
        if delta_hours > previous.duration_hours + 1e-6:
            gaps += 1
    if gaps:
        warnings.append(f"{gaps} timestamp gaps exceed the preceding interval duration. Missing intervals were not interpolated.")
    return ReplayResult(
        run_id=run_id,
        engine_version=ENGINE_VERSION,
        status="complete",
        project_id=scenario.project_id,
        observed_start=scenario.intervals[0].timestamp,
        observed_end=scenario.intervals[-1].timestamp,
        input_interval_count=len(scenario.intervals),
        coverage_warnings=warnings,
        summaries=summaries,
        wait_sensitivity=waits,
        ledger=all_ledger,
    )
