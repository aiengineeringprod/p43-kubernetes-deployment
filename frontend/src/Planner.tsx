import { useEffect, useState } from "react";
import { Play, RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { apiFetch, ApiFailure } from "./api";
import { DEFAULT_FORM, buildPlanBody, decisionHeadline, violationCodes, type PlanForm } from "./logic";
import type { PlanList, PlanView, RolloutList, RolloutView, Scenario } from "./types";

const scenarios: [Scenario, string][] = [
  ["applied", "Clean apply"],
  ["transient_read_error", "Two transient read errors (retried)"],
  ["timeout_before_apply", "Deadline before the write"],
  ["timeout_after_apply", "Write lands, acknowledgement lost"],
];

function newKey(prefix: string): string {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function Planner() {
  const [form, setForm] = useState<PlanForm>(DEFAULT_FORM);
  const [plans, setPlans] = useState<PlanView[]>([]);
  const [selected, setSelected] = useState<PlanView | null>(null);
  const [rollouts, setRollouts] = useState<RolloutView[]>([]);
  const [scenario, setScenario] = useState<Scenario>("applied");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadPlans = async () => {
    try {
      const body = await apiFetch<PlanList>("/api/v1/deployments/plans");
      setPlans(body.items);
    } catch (failure) {
      setError(failure instanceof ApiFailure ? failure.message : "Could not load plans");
    }
  };

  useEffect(() => { void loadPlans(); }, []);

  const set = <K extends keyof PlanForm>(key: K, value: PlanForm[K]) => setForm((previous) => ({ ...previous, [key]: value }));

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const plan = await apiFetch<PlanView>("/api/v1/deployments/plans", undefined, {
        method: "POST",
        body: JSON.stringify(buildPlanBody(form)),
        headers: { "Idempotency-Key": newKey("plan") },
      });
      setSelected(plan);
      setRollouts([]);
      await loadPlans();
    } catch (failure) {
      setError(failure instanceof ApiFailure ? `${failure.code}: ${failure.message}` : "Could not create the plan");
    } finally {
      setBusy(false);
    }
  };

  const choose = async (plan: PlanView) => {
    setSelected(plan);
    setError("");
    try {
      const body = await apiFetch<RolloutList>(`/api/v1/deployments/plans/${plan.plan_id}/rollouts`);
      setRollouts(body.items);
    } catch (failure) {
      setError(failure instanceof ApiFailure ? failure.message : "Could not load rollouts");
    }
  };

  const roll = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      const attempt = await apiFetch<RolloutView>(`/api/v1/deployments/plans/${selected.plan_id}/rollouts`, undefined, {
        method: "POST",
        body: JSON.stringify({ fixture_scenario: scenario }),
        headers: { "Idempotency-Key": newKey("rollout") },
      });
      setRollouts([attempt, ...rollouts]);
    } catch (failure) {
      setError(failure instanceof ApiFailure ? `${failure.code}: ${failure.message}` : "The rollout did not start");
    } finally {
      setBusy(false);
    }
  };

  const numberField = (label: string, key: keyof PlanForm, min: number, max: number) => (
    <label>{label}
      <input type="number" min={min} max={max} value={form[key] as number} onChange={(event) => set(key, Number(event.target.value) as never)} />
    </label>
  );

  return (
    <section className="fade-in">
      <div className="section-heading">
        <span className="eyebrow">WORKSPACE / PLAN, VERIFY, ROLL OUT</span>
        <h1>Deployment Planner</h1>
        <p>Describe a workload. Policy checks run before anything is allowed, and only an allowed plan can roll out. Every rollout reports what it wrote and what it did not.</p>
      </div>
      {error && <div className="error-banner" role="alert">{error}<button aria-label="Dismiss error" onClick={() => setError("")}>x</button></div>}

      <div className="planner-grid">
        <form className="card planner-form" onSubmit={submit} aria-label="Deployment plan">
          <h2>Workload spec</h2>
          <div className="form-row">
            <label>Service<input value={form.service} onChange={(event) => set("service", event.target.value)} /></label>
            <label>Namespace<input value={form.namespace} onChange={(event) => set("namespace", event.target.value)} /></label>
          </div>
          <label>Image (pin by digest)<input value={form.image} onChange={(event) => set("image", event.target.value)} /></label>
          <div className="form-row four">
            {numberField("Replicas", "replicas", 1, 50)}
            {numberField("CPU req (m)", "cpuRequest", 10, 8000)}
            {numberField("CPU limit (m)", "cpuLimit", 10, 16000)}
            {numberField("Deadline (ms)", "deadlineMs", 100, 30000)}
          </div>
          <div className="form-row four">
            {numberField("Mem req (Mi)", "memRequest", 16, 16384)}
            {numberField("Mem limit (Mi)", "memLimit", 16, 32768)}
            {numberField("Min replicas", "minReplicas", 1, 50)}
            {numberField("Max replicas", "maxReplicas", 1, 50)}
          </div>
          <div className="form-row four">
            {numberField("CPU target %", "cpuTarget", 1, 100)}
            {numberField("PDB min available", "pdbMinAvailable", 0, 50)}
            <label>Readiness path<input value={form.readiness} onChange={(event) => set("readiness", event.target.value)} /></label>
            <label>Liveness path<input value={form.liveness} onChange={(event) => set("liveness", event.target.value)} /></label>
          </div>
          <fieldset>
            <legend>Environment</legend>
            {form.envRows.map((row, index) => (
              <div className="env-row" key={index}>
                <input aria-label={`Variable ${index + 1} name`} value={row.name}
                  onChange={(event) => set("envRows", form.envRows.map((item, i) => (i === index ? { ...item, name: event.target.value } : item)))} />
                <select aria-label={`Variable ${index + 1} source`} value={row.source}
                  onChange={(event) => set("envRows", form.envRows.map((item, i) => (i === index ? { ...item, source: event.target.value as "secret" | "literal" } : item)))}>
                  <option value="secret">secret reference</option>
                  <option value="literal">literal value</option>
                </select>
                <input aria-label={`Variable ${index + 1} value`} value={row.value}
                  onChange={(event) => set("envRows", form.envRows.map((item, i) => (i === index ? { ...item, value: event.target.value } : item)))} />
              </div>
            ))}
            <p className="hint">Try a literal value on a name like DB_PASSWORD. The policy refuses it, and the value is not stored.</p>
          </fieldset>
          <label>Purpose<input value={form.purpose} onChange={(event) => set("purpose", event.target.value)} /></label>
          <button className="primary" disabled={busy}>{busy ? "Checking..." : "Check against policy"}</button>
        </form>

        <div className="planner-side">
          {selected ? (
            <article className={`card decision ${selected.decision}`} aria-live="polite">
              {selected.decision === "allow" ? <ShieldCheck className="teal" /> : <ShieldAlert className="warn" />}
              <h2>{selected.decision === "allow" ? "Plan allowed" : "Plan denied"}</h2>
              <p>{decisionHeadline(selected)}</p>
              <small>Policy {selected.policy_version} / plan {selected.plan_id.slice(0, 8)}</small>
              {selected.violations.length > 0 && (
                <table className="data-table" aria-label="Policy violations">
                  <thead><tr><th>Code</th><th>Field</th><th>Why</th></tr></thead>
                  <tbody>
                    {selected.violations.map((violation, index) => (
                      <tr key={`${violation.code}-${index}`}><td><code>{violation.code}</code></td><td>{violation.field}</td><td>{violation.message}</td></tr>
                    ))}
                  </tbody>
                </table>
              )}
              {selected.decision === "allow" && (
                <div className="rollout-box">
                  <label>Fixture scenario
                    <select value={scenario} onChange={(event) => setScenario(event.target.value as Scenario)}>
                      {scenarios.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
                    </select>
                  </label>
                  <button className="primary" onClick={roll} disabled={busy}><Play size={15} /> Roll out this plan</button>
                </div>
              )}
              {rollouts.length > 0 && (
                <ul className="attempts" aria-label="Rollout attempts">
                  {rollouts.map((attempt) => (
                    <li key={attempt.rollout_id} className={`attempt ${attempt.outcome}`}>
                      <strong>{attempt.outcome}</strong>{attempt.error_code && <code>{attempt.error_code}</code>}
                      <span>reads {attempt.read_attempts} / wrote {attempt.wrote ? "yes" : "no"} / deadline {attempt.deadline_ms} ms</span>
                      <small>{attempt.detail}</small>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ) : (
            <article className="card"><h2>No plan selected</h2><p>Check a spec on the left. The result appears here, with each violation named.</p></article>
          )}

          <article className="card">
            <div className="table-head"><h2>Recent plans</h2><button className="icon-button" aria-label="Refresh plans" onClick={loadPlans}><RefreshCw size={15} /></button></div>
            <table className="data-table" aria-label="Recent plans">
              <thead><tr><th>Service</th><th>Namespace</th><th>Decision</th><th>Codes</th></tr></thead>
              <tbody>
                {plans.map((plan) => (
                  <tr key={plan.plan_id} className="clickable" onClick={() => choose(plan)}>
                    <td>{plan.service}</td><td>{plan.namespace}</td>
                    <td><span className={`tag ${plan.decision === "allow" ? "" : "warn"}`}>{plan.decision}</span></td>
                    <td>{violationCodes(plan.violations).join(", ") || "none"}</td>
                  </tr>
                ))}
                {plans.length === 0 && <tr><td colSpan={4}>No plans yet for this tenant.</td></tr>}
              </tbody>
            </table>
          </article>
        </div>
      </div>
    </section>
  );
}
