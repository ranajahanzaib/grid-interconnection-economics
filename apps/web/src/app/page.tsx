"use client";

import { ChangeEvent, useEffect, useMemo, useState } from "react";

type InputRow = {
  timestamp: string;
  duration_hours: number;
  price_usd_per_mwh: number;
  available_generation_mwh: number;
  baseline_curtailment_mwh: number | null;
  provenance: string;
};
type LedgerRow = {
  timestamp: string;
  scenario: string;
  market_price_usd_per_mwh: number;
  available_generation_mwh: number;
  additional_connection_curtailed_mwh: number;
  net_export_mwh: number;
  battery_soc_mwh: number;
  net_operating_cash_flow_usd: number;
  source_quality_flags: string[];
};
type Result = {
  run_id: string;
  observed_start: string;
  observed_end: string;
  input_interval_count: number;
  coverage_warnings: string[];
  summaries: Record<string, Record<string, number>>;
  wait_sensitivity: { wait_days: number; non_firm_advantage_usd: number; discounted_non_firm_advantage_usd: number; non_firm_favored: boolean }[];
  ledger: LedgerRow[];
};
type CsvParse = { data: Record<string, string>[]; errors: { message: string; row?: number }[] };
type QueueProject = {
  record_id: string; project_name: string | null; queue_id: string; status: string;
  county: string | null; state: string | null; point_of_interconnection: string | null;
  technology: string; generation_capacity_mw: number | null; storage_power_capacity_mw: number | null;
  storage_energy_capacity_mwh: number | null; queue_entry_date: string | null;
};

const apiBase = process.env.NEXT_PUBLIC_REPLAY_API_URL ?? "http://localhost:8000";
const expectedColumns = ["timestamp", "price_usd_per_mwh", "available_generation_mwh"];
const money = (value: number) => new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(value);
const number = (value: number, digits = 1) => new Intl.NumberFormat("en-US", { maximumFractionDigits: digits }).format(value);

function cumulative(rows: LedgerRow[], scenario: string): number[] {
  let total = 0;
  return rows.filter((r) => r.scenario === scenario).map((r) => (total += r.net_operating_cash_flow_usd));
}

function RevenueChart({ result }: { result: Result }) {
  const firm = cumulative(result.ledger, "immediate_firm");
  const flex = cumulative(result.ledger, "immediate_non_firm");
  if (!firm.length) return null;
  const all = [...firm, ...flex];
  const min = Math.min(0, ...all);
  const max = Math.max(1, ...all);
  const y = (v: number) => 166 - ((v - min) / (max - min || 1)) * 150;
  const path = (values: number[]) => values.map((v, i) => `${i ? "L" : "M"}${(i / Math.max(1, values.length - 1)) * 760},${y(v)}`).join(" ");
  return (
    <svg className="chart" viewBox="0 0 760 190" role="img" aria-labelledby="revenue-chart-title revenue-chart-description">
      <title id="revenue-chart-title">Cumulative operating cash flow</title>
      <desc id="revenue-chart-description">Firm connection: {money(firm.at(-1) ?? 0)}. Non-firm connection: {money(flex.at(-1) ?? 0)}. Lines use uploaded hourly prices and generation.</desc>
      <line x1="0" y1={y(0)} x2="760" y2={y(0)} className="chart-zero" />
      <path d={path(firm)} className="line-firm" />
      <path d={path(flex)} className="line-flex" />
    </svg>
  );
}

function WaitSensitivityChart({ points }: { points: Result["wait_sensitivity"] }) {
  if (!points.length) return null;
  const values = points.map((point) => point.non_firm_advantage_usd);
  const min = Math.min(0, ...values);
  const max = Math.max(0, ...values);
  const y = (value: number) => 157 - ((value - min) / (max - min || 1)) * 142;
  const x = (index: number) => points.length === 1 ? 0 : index / (points.length - 1) * 760;
  const path = points.map((point, index) => `${index ? "L" : "M"}${x(index)},${y(point.non_firm_advantage_usd)}`).join(" ");
  return <section className="panel sensitivity-panel"><div className="panel-heading"><div><div className="section-kicker">WAIT-DURATION SENSITIVITY</div><h3>How the delay changes the comparison</h3></div><span className="step-index">30-DAY STEPS</span></div><p className="small-note">Positive values favor immediate flexible access; negative values favor delayed firm access. The search is limited to this replay’s observed interval.</p><svg className="chart sensitivity-chart" viewBox="0 0 760 180" role="img" aria-labelledby="wait-chart-title wait-chart-description"><title id="wait-chart-title">Non-firm operating cash-flow advantage by firm-connection wait duration</title><desc id="wait-chart-description">The curve shows the difference between immediate non-firm and delayed firm net operating cash flow at {points.length} wait durations.</desc><line x1="0" y1={y(0)} x2="760" y2={y(0)} className="chart-zero"/><path d={path} className="line-flex"/>{points.map((point,index)=><circle key={point.wait_days} cx={x(index)} cy={y(point.non_firm_advantage_usd)} r="3" className={point.non_firm_favored?"point-positive":"point-negative"}><title>{point.wait_days} day wait: {money(point.non_firm_advantage_usd)} advantage</title></circle>)}</svg><div className="chart-axis"><span>{points[0].wait_days} days</span><span>{points.at(-1)?.wait_days ?? 0} days</span></div><details className="sensitivity-table"><summary>Inspect wait-duration values</summary><div className="table-scroll"><table><thead><tr><th>Wait</th><th>Undiscounted advantage</th><th>Discounted advantage</th><th>Favored case</th></tr></thead><tbody>{points.map((point)=><tr key={point.wait_days}><td>{point.wait_days} days</td><td>{money(point.non_firm_advantage_usd)}</td><td>{money(point.discounted_non_firm_advantage_usd)}</td><td>{point.non_firm_favored?"Immediate non-firm":point.non_firm_advantage_usd===0?"Tie":"Delayed firm"}</td></tr>)}</tbody></table></div></details></section>;
}

export default function Home() {
  const [rows, setRows] = useState<InputRow[]>([]);
  const [fileName, setFileName] = useState("");
  const [sourceReference, setSourceReference] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [light, setLight] = useState(false);
  const [saved, setSaved] = useState(false);
  const [queueProjects, setQueueProjects] = useState<QueueProject[]>([]);
  const [queueSearch, setQueueSearch] = useState("");
  const [queueTechnology, setQueueTechnology] = useState("all");
  const [project, setProject] = useState("CAISO solar + storage project");
  const [selectedProjectId, setSelectedProjectId] = useState("");
  const [exportMw, setExportMw] = useState(100);
  const [flexMw, setFlexMw] = useState(60);
  const [waitDays, setWaitDays] = useState(360);
  const [upgradeDays, setUpgradeDays] = useState(730);
  const [discountRate, setDiscountRate] = useState(0);
  const [batteryMw, setBatteryMw] = useState(0);
  const [batteryMwh, setBatteryMwh] = useState(0);
  const [chargeEfficiency, setChargeEfficiency] = useState(95);
  const [dischargeEfficiency, setDischargeEfficiency] = useState(95);
  const [dischargeThreshold, setDischargeThreshold] = useState(0);
  const [cyclingCost, setCyclingCost] = useState(0);
  const [curtailFee, setCurtailFee] = useState(0);

  const negativePriceHours = useMemo(() => rows.filter((r) => r.price_usd_per_mwh < 0).length, [rows]);
  const filteredProjects = useMemo(() => queueProjects.filter((record) => {
    const text = `${record.record_id} ${record.project_name ?? ""} ${record.county ?? ""} ${record.point_of_interconnection ?? ""}`.toLowerCase();
    return text.includes(queueSearch.toLowerCase()) && (queueTechnology === "all" || record.technology === queueTechnology);
  }).slice(0, 8), [queueProjects, queueSearch, queueTechnology]);

  useEffect(() => {
    fetch("/data/caiso-solar-queue.json").then((response) => response.ok ? response.json() : Promise.reject(new Error("Queue dataset unavailable")))
      .then((payload: { records: QueueProject[] }) => setQueueProjects(payload.records))
      .catch(() => setQueueProjects([]));
  }, []);

  async function parseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(""); setResult(null); setSaved(false); setFileName(file.name);
    try {
      const Papa = (await import("papaparse")).default;
      const text = await file.text();
      const parsed = Papa.parse<Record<string, string>>(text, { header: true, skipEmptyLines: "greedy", dynamicTyping: false, transformHeader: (header) => header.trim() });
      const parseResult = parsed as CsvParse;
      if (parseResult.errors.length) throw new Error(`CSV parsing failed on row ${parseResult.errors[0].row ?? "?"}: ${parseResult.errors[0].message}`);
      const columns = Object.keys(parseResult.data[0] ?? {}).map((key) => key.trim());
      const missing = expectedColumns.filter((key) => !columns.includes(key));
      if (missing.length) throw new Error(`Missing required CSV column${missing.length > 1 ? "s" : ""}: ${missing.join(", ")}`);
      if (parseResult.data.length > 50000) throw new Error("The file exceeds the 50,000 interval limit.");
      const normalized = parseResult.data.map((r, index) => {
        const timestamp = new Date(r.timestamp);
        const price = Number(r.price_usd_per_mwh);
        const generation = Number(r.available_generation_mwh);
        const duration = r.duration_hours ? Number(r.duration_hours) : 1;
        const baselineRaw = r.baseline_curtailment_mwh?.trim();
        const baseline = baselineRaw ? Number(baselineRaw) : null;
        if (!r.timestamp?.trim() || !r.price_usd_per_mwh?.trim() || !r.available_generation_mwh?.trim() || !/(Z|[+-]\d{2}:?\d{2})$/i.test(r.timestamp.trim()) || Number.isNaN(timestamp.getTime()) || !Number.isFinite(price) || !Number.isFinite(generation) || generation < 0 || !Number.isFinite(duration) || duration <= 0 || duration > 1 || (baseline !== null && (!Number.isFinite(baseline) || baseline < 0))) {
          throw new Error(`Invalid timestamp or numeric value at CSV row ${index + 2}.`);
        }
        return { timestamp: timestamp.toISOString(), duration_hours: duration, price_usd_per_mwh: price, available_generation_mwh: generation, baseline_curtailment_mwh: baseline, provenance: r.provenance?.trim() || `Imported from ${file.name}; source details not supplied` };
      });
      normalized.sort((a, b) => a.timestamp.localeCompare(b.timestamp));
      if (new Set(normalized.map((r) => r.timestamp)).size !== normalized.length) throw new Error("The file contains duplicate timestamps. Resolve revisions before replaying.");
      setRows(normalized); setError("");
    } catch (e) { setRows([]); setError(e instanceof Error ? e.message : "Could not read this CSV file."); }
  }

  async function runReplay() {
    if (!rows.length) { setError("Import an hourly CSV before running the replay."); return; }
    setBusy(true); setError(""); setResult(null);
    try {
      const response = await fetch(`${apiBase}/api/v1/replays`, {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ project_id: selectedProjectId || project, source_manifest: `File: ${fileName}. Source reference: ${sourceReference || "not supplied"}`, export_capacity_mw: Number(exportMw), non_firm_export_capacity_mw: Number(flexMw), delayed_connection_days: Number(waitDays), firm_upgrade_days: Number(upgradeDays), discount_rate_annual: Number(discountRate) / 100, non_firm_fee_usd_per_mwh: Number(curtailFee), battery: { power_mw: Number(batteryMw), energy_mwh: Number(batteryMwh), charge_efficiency: Number(chargeEfficiency) / 100, discharge_efficiency: Number(dischargeEfficiency) / 100, discharge_price_threshold: Number(dischargeThreshold), cycling_cost_usd_per_mwh: Number(cyclingCost), initial_soc_mwh: 0 }, intervals: rows }),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.detail ?? `Replay failed with status ${response.status}`);
      setResult(payload as Result);
    } catch (e) { setError(e instanceof Error ? e.message : `Could not reach the replay engine at ${apiBase}.`); }
    finally { setBusy(false); }
  }

  function saveRun() {
    if (!result) return;
    const previous = JSON.parse(localStorage.getItem("gridflex-saved-runs") ?? "[]") as { run_id: string; project_id: string; saved_at: string; summary: Record<string, number> }[];
    const item = { run_id: result.run_id, project_id: project, saved_at: new Date().toISOString(), summary: result.summaries.immediate_non_firm };
    localStorage.setItem("gridflex-saved-runs", JSON.stringify([item, ...previous.filter((x) => x.run_id !== result.run_id)].slice(0, 20)));
    setSaved(true);
  }

  function exportLedger() {
    if (!result) return;
    const header = ["timestamp", "scenario", "market_price_usd_per_mwh", "available_generation_mwh", "additional_connection_curtailed_mwh", "net_export_mwh", "battery_soc_mwh", "net_operating_cash_flow_usd", "source_quality_flags"];
    const lines = [header.join(","), ...result.ledger.map((r) => [r.timestamp, r.scenario, r.market_price_usd_per_mwh, r.available_generation_mwh, r.additional_connection_curtailed_mwh, r.net_export_mwh, r.battery_soc_mwh, r.net_operating_cash_flow_usd, `"${r.source_quality_flags.join("; ").replaceAll('"', '""')}"`].join(","))];
    const link = document.createElement("a"); link.href = URL.createObjectURL(new Blob([lines.join("\n")], { type: "text/csv" })); link.download = `gridflex-${result.run_id}-ledger.csv`; link.click(); URL.revokeObjectURL(link.href);
  }

  const nonFirm = result?.summaries.immediate_non_firm;
  const delayed = result?.summaries.delayed_firm;
  const advice = nonFirm && delayed ? nonFirm.net_operating_cash_flow_usd - delayed.net_operating_cash_flow_usd : null;
  const breakEven = result?.wait_sensitivity.find((point, index, points) => point.non_firm_favored && (index === 0 || !points[index - 1].non_firm_favored))?.wait_days;

  return (
    <main className={light ? "app light" : "app"}>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="topbar">
        <a className="brand" href="#main-content" aria-label="GridFlex home"><span className="brand-mark">G</span><span>GridFlex <small>CONNECTION ECONOMICS</small></span></a>
        <nav aria-label="Primary navigation"><a className="active" href="#workbench">Workbench</a><a href="#data">Data &amp; provenance</a><a href="#method">Methodology</a></nav>
        <div className="top-actions"><span className="status-dot" aria-hidden="true" /> LOCAL WORKSPACE <button className="theme-button" onClick={() => setLight(!light)} aria-label={`Switch to ${light ? "dark" : "light"} theme`}>{light ? "☾" : "☼"}</button></div>
      </header>

      <div id="main-content" className="content">
        <section className="hero" id="workbench">
          <div><div className="eyebrow"><span>CAISO · SOLAR + STORAGE</span><span className="observed-pill">HISTORICAL REPLAY WORKBENCH</span></div><h1>Connect earlier.<br /><em>Measure what flexibility costs.</em></h1><p>Replay observed prices and a project’s generation profile to compare non-firm operation with waiting for firm capacity.</p></div>
          <div className="hero-note"><span className="note-symbol">↗</span><div><strong>A counterfactual, grounded in evidence.</strong><span>Every result is tied to the intervals, provenance and assumptions you supply.</span></div></div>
        </section>

        <div className="workspace-grid">
          <aside className="setup-column" aria-label="Replay inputs">
            <section className="panel queue-panel" aria-labelledby="queue-title">
              <div className="panel-heading"><div><div className="section-kicker">QUEUE SNAPSHOT · END OF 2025</div><h2 id="queue-title">CAISO solar projects</h2></div><span className="step-index">{number(queueProjects.length, 0)} PROJECTS</span></div>
              <p className="muted">LBNL Queued Up 2026 · observed through Dec 31, 2025. Search the published queue and select a record for this workbench.</p>
              <label className="sr-only" htmlFor="queue-search">Search projects by name, queue ID, county, or point of interconnection</label>
              <input id="queue-search" className="queue-search" value={queueSearch} onChange={(e) => setQueueSearch(e.target.value)} placeholder="Search name, ID, county, POI…" />
              <label className="sr-only" htmlFor="queue-tech">Filter by technology</label>
              <select id="queue-tech" className="queue-search queue-filter" value={queueTechnology} onChange={(e) => setQueueTechnology(e.target.value)}><option value="all">Solar + solar-storage</option><option value="Solar">Standalone solar</option><option value="Solar+Battery">Solar + battery</option></select>
              <div className="queue-results" role="list" aria-label="Matching CAISO projects">{filteredProjects.map((record) => <button key={record.record_id} className={`queue-result ${selectedProjectId === record.record_id ? "selected" : ""}`} onClick={() => { setProject(record.project_name || record.record_id); setSelectedProjectId(record.record_id); }} role="listitem"><span><strong>{record.project_name || record.queue_id}</strong><small>{record.county?.trim() || "County not reported"}, {record.state?.trim() || "CA"} · {record.technology}</small></span><span className={`queue-status status-${record.status}`}>{record.status}</span></button>)}</div>
              <p className="queue-footnote">Attribution: Lawrence Berkeley National Laboratory and GridTracker · <a href="https://emp.lbl.gov/publications/queued-2026-edition-characteristics" target="_blank" rel="noreferrer">CC BY 4.0 source ↗</a></p>
              {queueProjects.length > 0 && (() => { const selected = queueProjects.find((record) => record.record_id === selectedProjectId); return selected ? <div className="selected-project"><b>Queue record selected</b><span>{selected.record_id} · {selected.status} · {selected.generation_capacity_mw == null ? "Generation MW not reported" : `${number(selected.generation_capacity_mw)} MW generation`}</span><span>{selected.storage_power_capacity_mw == null ? "Storage power not reported" : `${number(selected.storage_power_capacity_mw)} MW storage`} · {selected.storage_energy_capacity_mwh == null ? "Storage energy capacity not reported" : `${number(selected.storage_energy_capacity_mwh)} MWh storage`}</span><span>POI: {selected.point_of_interconnection || "not provided"} · electrical node mapping unverified</span></div> : null; })()}
            </section>
            <section className="panel import-panel" id="data">
              <div className="panel-heading"><div><div className="section-kicker">01 / HISTORICAL INPUT</div><h2>Bring your data</h2></div><span className="step-index">CSV</span></div>
              <p className="muted">Use interval observations with source references. No market data is included until you provide it.</p>
              <label className="drop-zone" htmlFor="csv-file"><span className="upload-icon">↑</span><strong>{fileName || "Choose an hourly CSV"}</strong><span>{rows.length ? `${number(rows.length, 0)} intervals loaded` : "select a file · up to 50,000 intervals"}</span><input id="csv-file" type="file" accept=".csv,text/csv" onChange={parseFile} /></label>
              <label className="field-label">Source URL or dataset reference<input value={sourceReference} onChange={(e) => setSourceReference(e.target.value)} placeholder="e.g. CAISO OASIS report URL, retrieval date" /></label>
              <div className="input-meta"><span><b>{rows.length ? "●" : "○"}</b> {rows.length ? "INPUT VALIDATED" : "AWAITING INPUT"}</span>{rows.length > 0 && <span>{negativePriceHours} negative-price intervals</span>}</div>
              <details className="schema-details"><summary>Required CSV format</summary><p>Required: <code>timestamp</code> (with UTC offset), <code>price_usd_per_mwh</code>, <code>available_generation_mwh</code>. Optional: <code>duration_hours</code>, <code>baseline_curtailment_mwh</code>, <code>provenance</code>.</p><button className="text-button" onClick={() => { const a=document.createElement("a"); a.href=URL.createObjectURL(new Blob(["timestamp,price_usd_per_mwh,available_generation_mwh,duration_hours,baseline_curtailment_mwh,provenance\n"], {type:"text/csv"})); a.download="gridflex-input-template.csv"; a.click(); URL.revokeObjectURL(a.href); }}>Download column template ↓</button></details>
            </section>

            <section className="panel scenario-panel">
              <div className="panel-heading"><div><div className="section-kicker">02 / PROJECT + AGREEMENT</div><h2>Scenario assumptions</h2></div><span className="step-index">EDIT</span></div>
              <label className="field-label">Project reference<input value={project} onChange={(e) => { setProject(e.target.value); setSelectedProjectId(""); }} /></label>
              <div className="field-row"><label className="field-label">Firm export <span>MW</span><input type="number" min="0.01" value={exportMw} onChange={(e) => setExportMw(Number(e.target.value))} /></label><label className="field-label">Flexible export <span>MW</span><input type="number" min="0.01" value={flexMw} onChange={(e) => setFlexMw(Number(e.target.value))} /></label></div>
              <label className="field-label range-label">Wait for firm connection <output>{waitDays} days</output><input type="range" min="0" max="1095" step="30" value={waitDays} onChange={(e) => setWaitDays(Number(e.target.value))} /></label>
              <div className="field-row"><label className="field-label">Firm upgrade day <span>days</span><input type="number" min="0" max="3650" value={upgradeDays} onChange={(e) => setUpgradeDays(Number(e.target.value))} /></label><label className="field-label">Discount rate <span>% / year</span><input type="number" min="0" max="100" step="0.25" value={discountRate} onChange={(e) => setDiscountRate(Number(e.target.value))} /></label></div>
              <div className="subsection-label">BATTERY · CURTAILMENT RECOVERY</div>
              <p className="muted">Starting battery capacity is zero. Configure only a project-supported system; initial state of charge is zero for each case.</p>
              <div className="field-row"><label className="field-label">Power <span>MW</span><input type="number" min="0" value={batteryMw} onChange={(e) => setBatteryMw(Number(e.target.value))} /></label><label className="field-label">Energy <span>MWh</span><input type="number" min="0" value={batteryMwh} onChange={(e) => setBatteryMwh(Number(e.target.value))} /></label></div>
              <div className="field-row"><label className="field-label">Charge efficiency <span>%</span><input type="number" min="0.01" max="100" step="0.5" value={chargeEfficiency} onChange={(e) => setChargeEfficiency(Number(e.target.value))} /></label><label className="field-label">Discharge efficiency <span>%</span><input type="number" min="0.01" max="100" step="0.5" value={dischargeEfficiency} onChange={(e) => setDischargeEfficiency(Number(e.target.value))} /></label></div>
              <div className="field-row"><label className="field-label">Discharge price threshold <span>USD / MWh</span><input type="number" value={dischargeThreshold} onChange={(e) => setDischargeThreshold(Number(e.target.value))} /></label><label className="field-label">Cycling cost <span>USD / MWh</span><input type="number" min="0" value={cyclingCost} onChange={(e) => setCyclingCost(Number(e.target.value))} /></label></div>
              <label className="field-label">Flexible agreement fee <span>USD / MWh</span><input type="number" min="0" value={curtailFee} onChange={(e) => setCurtailFee(Number(e.target.value))} /></label>
              <div className="assumption-note">Battery charges only from renewable energy that would otherwise be export-restricted. Discharge uses the selected observed price interval.</div>
              <button className="run-button" onClick={runReplay} disabled={busy || !rows.length}>{busy ? <><span className="spinner" /> Replaying observed intervals…</> : <>Run historical replay <span>→</span></>}</button>
              {error && <p className="error-message" role="alert">{error}</p>}
              <p className="api-hint">Engine: <code>{apiBase}</code></p>
            </section>
          </aside>

          <section className="results-column" aria-live="polite">
            {!result ? <div className="panel empty-state"><div className="empty-orbit"><span>↗</span></div><div className="section-kicker">DECISION REVIEW</div><h2>Compare earlier access<br />against queue delay.</h2><p>Load market price intervals and a matching generation profile to calculate the financial difference. The workbench will show coverage, assumptions and interval details alongside the result.</p><div className="empty-checks"><span>01 <b>Upload timestamped observations</b></span><span>02 <b>Set a flexible agreement and battery</b></span><span>03 <b>Run and inspect the replay ledger</b></span></div><div className="missing-data-note"><span>i</span><span><strong>Waiting for verified inputs</strong><br />No historical prices or queue projects are bundled in this workspace.</span></div></div> : <>
              <div className="result-title"><div><div className="section-kicker">REPLAY RESULT · {result.run_id}</div><h2>{advice !== null && advice > 0 ? "Earlier access outperformed queue delay" : "Queue delay outperformed earlier access"}</h2><p>{new Date(result.observed_start).toLocaleDateString()} – {new Date(result.observed_end).toLocaleDateString()} · {number(result.input_interval_count, 0)} intervals · counterfactual operating cash flow</p></div><div className="result-actions"><button className="outline-button" onClick={saveRun}>{saved ? "Saved ✓" : "Save run"}</button><button className="outline-button" onClick={exportLedger}>Export ledger ↓</button></div></div>
              <div className="metric-grid"><article className="metric-card lead-metric"><span>NON-FIRM ADVANTAGE VS WAIT</span><strong>{money(advice ?? 0)}</strong><small>{advice !== null && advice > 0 ? "Earlier operation led in this replay" : "Waiting led in this replay"}</small></article><article className="metric-card"><span>FIRST FLEXIBLE-FAVORED WAIT</span><strong>{breakEven === undefined ? "Not found" : `${number(breakEven, 0)}d`}</strong><small>First positive point in the 30-day search grid</small></article><article className="metric-card"><span>NEGATIVE-PRICE EXPORT EXPOSURE</span><strong>{money(nonFirm?.negative_price_revenue_usd ?? 0)}</strong><small>{number(nonFirm?.negative_price_exports_mwh ?? 0)} MWh exported below $0/MWh</small></article><article className="metric-card"><span>BATTERY DISCHARGE</span><strong>{number(nonFirm?.battery_discharge_output_mwh ?? 0)} MWh</strong><small>Flexible-connection case · modeled output</small></article></div>
              <section className="panel chart-panel"><div className="panel-heading"><div><div className="section-kicker">CUMULATIVE CASH FLOW</div><h3>Access has an operating value curve</h3></div><span className="chart-legend"><i className="legend-firm" /> Firm <i className="legend-flex" /> Flexible</span></div><RevenueChart result={result} /><div className="chart-axis"><span>{new Date(result.observed_start).toLocaleDateString()}</span><span>{new Date(result.observed_end).toLocaleDateString()}</span></div><p className="chart-caption">Theoretical firm access and flexible connection use the same uploaded generation and prices. Delayed firm results begin after the selected wait.</p></section>
              <WaitSensitivityChart points={result.wait_sensitivity} />
              <div className="comparison-grid"><section className="panel comparison-panel"><div className="section-kicker">OPERATING SCENARIOS</div><h3>What the replay says</h3>{Object.entries(result.summaries).map(([name, summary]) => <div className="scenario-row" key={name}><span><i className={name.includes("firm") && !name.includes("non") ? "firm-dot" : "flex-dot"} />{name.replaceAll("_", " ")}</span><strong>{money(summary.net_operating_cash_flow_usd)}</strong></div>)}<p className="small-note">Revenue reflects observed interval prices and modeled exports. Capital cost, taxes and ancillary services are excluded.</p></section><section className="panel coverage-panel"><div className="section-kicker">INPUT COVERAGE &amp; CAVEATS</div><h3>Read before relying on results</h3>{result.coverage_warnings.map((warning) => <p className="warning-item" key={warning}><span>!</span>{warning}</p>)}<p className="source-manifest"><b>Source reference</b><br />{fileName}<br />{sourceReference || "No source URL or dataset reference supplied."}<br />Verify source revision, timezone and node mapping.</p></section></div>
              <section className="panel ledger-panel"><div className="panel-heading"><div><div className="section-kicker">AUDIT TRAIL</div><h3>Interval ledger</h3></div><span className="step-index">{number(result.ledger.length, 0)} ROWS</span></div><div className="table-scroll"><table><thead><tr><th>Interval</th><th>Case</th><th>Price</th><th>Generation</th><th>Curtailed</th><th>Export</th><th>Net cash flow</th></tr></thead><tbody>{result.ledger.slice(0, 60).map((row, i) => <tr key={`${row.scenario}-${row.timestamp}-${i}`}><td>{new Date(row.timestamp).toLocaleString()}</td><td>{row.scenario.replaceAll("_", " ")}</td><td>{money(row.market_price_usd_per_mwh)}</td><td>{number(row.available_generation_mwh)} MWh</td><td>{number(row.additional_connection_curtailed_mwh)} MWh</td><td>{number(row.net_export_mwh)} MWh</td><td>{money(row.net_operating_cash_flow_usd)}</td></tr>)}</tbody></table></div><p className="small-note">Showing first 60 interval-scenario rows. Export the complete ledger for reconciliation.</p></section>
            </>}
          </section>
        </div>
        <section id="method" className="method-footer"><div><span className="section-kicker">METHOD, IN PLAIN TERMS</span><p>This is a historical counterfactual, not a record of actual project earnings. It applies your generation profile and connection limits to supplied market prices; it does not forecast future prices or infer project curtailment from congestion.</p></div><span>ENGINE v0.1 · LOCAL REPLAY SERVICE</span></section>
        <footer><span>GRIDFLEX · NON-FIRM CONNECTION BACKTESTER</span><span>CAISO focus · USD · MWh · hourly input</span></footer>
      </div>
    </main>
  );
}
