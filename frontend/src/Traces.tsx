import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { apiFetch, ApiFailure } from "./api";
import type { SpanList } from "./types";

export default function Traces() {
  const [spans, setSpans] = useState<SpanList["items"]>([]);
  const [metrics, setMetrics] = useState<string[]>([]);
  const [error, setError] = useState("");

  const load = async () => {
    setError("");
    try {
      const body = await apiFetch<SpanList>("/api/v1/observability/traces?limit=40");
      setSpans(body.items);
      const text = await fetch("/metrics").then((response) => {
        if (!response.ok) throw new Error(`metrics returned ${response.status}`);
        return response.text();
      });
      setMetrics(text.split("\n").filter((line) => line.startsWith("p43_") && !line.includes("_bucket")).slice(0, 14));
    } catch (failure) {
      setError(failure instanceof ApiFailure ? failure.message : failure instanceof Error ? failure.message : "Could not load traces");
    }
  };

  useEffect(() => { void load(); }, []);

  return (
    <section className="fade-in">
      <div className="section-heading">
        <span className="eyebrow">WORKSPACE / OBSERVABILITY</span>
        <h1>Traces &amp; Metrics</h1>
        <p>Spans from ingress, policy, persistence and each rollout step. Attributes carry no secrets and no raw tenant IDs.</p>
      </div>
      {error && <div className="error-banner" role="alert">{error}</div>}
      <div className="table-head"><button className="secondary" onClick={load}><RefreshCw size={15} /> Refresh</button></div>
      <div className="table-wrap">
        <table className="data-table" aria-label="Recent spans">
          <thead><tr><th>Span</th><th>Duration (ms)</th><th>Trace</th><th>Attributes</th></tr></thead>
          <tbody>
            {spans.map((span) => (
              <tr key={span.span_id}>
                <td><code>{span.name}</code></td><td>{span.duration_ms}</td><td><code>{span.trace_id.slice(0, 12)}</code></td>
                <td><small>{Object.entries(span.attributes).map(([k, v]) => `${k}=${v}`).join(", ")}</small></td>
              </tr>
            ))}
            {spans.length === 0 && <tr><td colSpan={4}>No spans yet. Plan a deployment to see the path.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card">
        <h2>Prometheus counters</h2>
        <pre className="source-code"><code>{metrics.join("\n") || "Loading..."}</code></pre>
      </div>
    </section>
  );
}
