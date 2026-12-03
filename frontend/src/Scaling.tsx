import { useState } from "react";
import { apiFetch, ApiFailure } from "./api";
import { polylinePoints } from "./logic";
import type { ScalingSim } from "./types";

const CHART_W = 640;
const CHART_H = 180;

export default function Scaling() {
  const [minReplicas, setMin] = useState(2);
  const [maxReplicas, setMax] = useState(6);
  const [startReplicas, setStart] = useState(2);
  const [target, setTarget] = useState(70);
  const [stabilise, setStabilise] = useState(3);
  const [metricsText, setMetricsText] = useState("40, 95, 130, 160, 120, 60, 30, 25, 20");
  const [result, setResult] = useState<ScalingSim | null>(null);
  const [error, setError] = useState("");

  const run = async () => {
    setError("");
    const metrics = metricsText.split(/[\s,]+/).filter(Boolean).map(Number);
    try {
      const body = await apiFetch<ScalingSim>("/api/v1/scaling/simulations", undefined, {
        method: "POST",
        body: JSON.stringify({ min_replicas: minReplicas, max_replicas: maxReplicas, start_replicas: startReplicas, cpu_target_percent: target, stabilization_ticks: stabilise, metrics }),
      });
      setResult(body);
    } catch (failure) {
      setResult(null);
      setError(failure instanceof ApiFailure ? failure.message : "The simulation failed");
    }
  };

  const replicaSeries = result ? result.ticks.map((tick) => tick.applied) : [];
  const metricSeries = result ? result.ticks.map((tick) => tick.metric_percent) : [];

  return (
    <section className="fade-in">
      <div className="section-heading">
        <span className="eyebrow">WORKSPACE / AUTOSCALING</span>
        <h1>Scaling Simulator</h1>
        <p>Feed a CPU series through the HPA formula. The stabilisation window decides how fast the fleet is allowed to shrink.</p>
      </div>
      {error && <div className="error-banner" role="alert">{error}</div>}
      <form className="card planner-form" onSubmit={(event) => { event.preventDefault(); void run(); }} aria-label="Scaling inputs">
        <div className="form-row four">
          <label>Min replicas<input type="number" value={minReplicas} onChange={(e) => setMin(Number(e.target.value))} /></label>
          <label>Max replicas<input type="number" value={maxReplicas} onChange={(e) => setMax(Number(e.target.value))} /></label>
          <label>Start replicas<input type="number" value={startReplicas} onChange={(e) => setStart(Number(e.target.value))} /></label>
          <label>CPU target %<input type="number" value={target} onChange={(e) => setTarget(Number(e.target.value))} /></label>
        </div>
        <div className="form-row">
          <label>Stabilisation window (ticks)<input type="number" value={stabilise} onChange={(e) => setStabilise(Number(e.target.value))} /></label>
          <label>Observed CPU % per tick<input value={metricsText} onChange={(e) => setMetricsText(e.target.value)} /></label>
        </div>
        <button className="primary">Run simulation</button>
      </form>

      {result && (
        <div className="card">
          <svg viewBox={`0 0 ${CHART_W} ${CHART_H}`} className="scaling-chart" role="img" aria-label="Replica count and observed CPU per tick">
            <title>Replicas (teal) and observed CPU scaled to 200 percent (grey) per tick</title>
            <polyline className="series-metric" points={polylinePoints(metricSeries.map((value) => value / 2), CHART_W, CHART_H, 100)} />
            <polyline className="series-replicas" points={polylinePoints(replicaSeries.map((value) => (value / Math.max(maxReplicas, 1)) * 100), CHART_W, CHART_H, 100)} />
          </svg>
          <table className="data-table" aria-label="Simulation ticks">
            <thead><tr><th>Tick</th><th>CPU %</th><th>Current</th><th>Recommended</th><th>Applied</th><th>Action</th></tr></thead>
            <tbody>
              {result.ticks.map((tick) => (
                <tr key={tick.tick}><td>{tick.tick}</td><td>{tick.metric_percent}</td><td>{tick.current}</td><td>{tick.recommended}</td><td>{tick.applied}</td><td><span className="tag">{tick.action}</span></td></tr>
              ))}
            </tbody>
          </table>
          <p className="hint">Final replicas: {result.final_replicas}. Policy {result.policy_version}. Scale-up is immediate; scale-down waits for the window.</p>
        </div>
      )}
    </section>
  );
}
