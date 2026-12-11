"""Validated input and output models for historical replay."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Interval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    duration_hours: float = Field(default=1, gt=0, le=1)
    price_usd_per_mwh: float
    available_generation_mwh: float = Field(ge=0)
    baseline_curtailment_mwh: float | None = Field(default=None, ge=0)
    provenance: str = Field(min_length=1, max_length=300)

    @field_validator("timestamp")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Timestamps must include a timezone offset")
        return value.astimezone(UTC)


class Battery(BaseModel):
    power_mw: float = Field(default=0, ge=0)
    energy_mwh: float = Field(default=0, ge=0)
    charge_efficiency: float = Field(default=0.95, gt=0, le=1)
    discharge_efficiency: float = Field(default=0.95, gt=0, le=1)
    initial_soc_mwh: float = Field(default=0, ge=0)
    cycling_cost_usd_per_mwh: float = Field(default=0, ge=0)
    discharge_price_threshold: float = 0

    @model_validator(mode="after")
    def valid_initial_state(self) -> "Battery":
        if self.initial_soc_mwh > self.energy_mwh:
            raise ValueError("Initial state of charge cannot exceed battery energy capacity")
        return self


class Scenario(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: str = Field(min_length=1, max_length=120)
    source_manifest: str = Field(min_length=1, max_length=500)
    export_capacity_mw: float = Field(gt=0)
    non_firm_export_capacity_mw: float = Field(gt=0)
    non_firm_fee_usd_per_mwh: float = Field(default=0, ge=0)
    firm_fee_usd_per_mwh: float = Field(default=0, ge=0)
    delayed_connection_days: int = Field(default=365, ge=0, le=3650)
    firm_upgrade_days: int = Field(default=730, ge=0, le=3650)
    discount_rate_annual: float = Field(default=0, ge=0, le=1)
    battery: Battery = Field(default_factory=Battery)
    intervals: list[Interval] = Field(min_length=1, max_length=200000)

    @model_validator(mode="after")
    def validate_data(self) -> "Scenario":
        if self.non_firm_export_capacity_mw > self.export_capacity_mw:
            raise ValueError("Non-firm export capacity cannot exceed firm export capacity")
        times = [row.timestamp for row in self.intervals]
        if times != sorted(times) or len(set(times)) != len(times):
            raise ValueError("Intervals must be strictly ordered and unique")
        return self


class LedgerRow(BaseModel):
    timestamp: datetime
    duration_hours: float
    scenario: str
    market_price_usd_per_mwh: float
    available_generation_mwh: float
    baseline_curtailed_mwh: float
    additional_connection_curtailed_mwh: float
    solar_export_mwh: float
    battery_charge_mwh: float
    battery_discharge_mwh: float
    battery_soc_mwh: float
    battery_losses_mwh: float
    net_export_mwh: float
    export_limit_mw: float
    gross_energy_revenue_usd: float
    grid_import_cost_usd: float
    cycling_cost_usd: float
    net_operating_cash_flow_usd: float
    source_quality_flags: list[str]


class ReplayResult(BaseModel):
    run_id: str
    engine_version: str
    status: Literal["complete"]
    project_id: str
    observed_start: datetime
    observed_end: datetime
    input_interval_count: int
    coverage_warnings: list[str]
    summaries: dict[str, dict[str, float]]
    wait_sensitivity: list[dict[str, float | int | bool]]
    ledger: list[LedgerRow]
