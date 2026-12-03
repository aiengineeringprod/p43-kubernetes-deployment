import { useEffect, useState } from "react";
import { ArrowRight, BookOpen, CheckCircle2, Code2, Layers, Network, ShieldCheck, XCircle } from "lucide-react";
import { apiFetch } from "./api";
import { glossary, tools } from "./knowledge-data";

/** Backend modules on the source allowlist. The API rejects any other name. */
export const sourceModules = ["policy", "scaling", "contracts", "services", "cluster", "manifests", "topology", "auth", "config", "errors", "db", "api", "main"] as const;

const moduleCaptions: Record<string, string> = {
  policy: "The deterministic gate. Every rule is a function over the validated spec, so each decision is reproducible.",
  scaling: "The HPA formula and the scale-down stabilisation window, simulated tick by tick.",
  contracts: "Versioned request and response models. Unknown fields are refused, and tenant is never a body field.",
  services: "Plans, rollouts and idempotency. Reads retry within a bound; writes do not, and unknown outcomes are recorded.",
  cluster: "The cluster adapter boundary and the fixture that scripts timeouts, lost acknowledgements and transient reads.",
  manifests: "The offline checker for probes, limits, secret references, file layout and the default-deny NetworkPolicy.",
  topology: "Builds the diagram from the manifest files. It never contacts a cluster.",
  auth: "X-API-Key to tenant, caller and scopes. Constant-time key comparison, and deny by default.",
  config: "Runtime settings and the AUTH_KEYS parser. Secrets arrive from the environment only.",
  errors: "The error codes the API returns, so clients can act on each one.",
  db: "PostgreSQL tables: plans, rollout attempts and audit events, with tenant-scoped unique keys.",
  api: "The versioned routes, each with a scope, a summary and tags for the OpenAPI document.",
  main: "The app factory: the error envelope, request IDs, metrics and the health probes.",
};

/** The planning flow: a spec is checked, recorded, and only then may roll out. */
export function PlanFlow() {
  const steps = ["Spec", "Contract", "Policy", "Record", "Rollout"];
  return (
    <figure className="card flow-figure" aria-label="From spec to rollout, with the policy gate before any change">
      <svg viewBox="0 0 940 170" role="img" aria-labelledby="plan-flow-title">
        <title id="plan-flow-title">Five steps. The policy gate sits between the contract and the record, and a denied plan cannot reach rollout.</title>
        <path className="flow-track" d="M80 80 H860" />
        <path className="flow-pulse" d="M80 80 H860" />
        {steps.map((label, index) => {
          const x = 80 + index * 195;
          return (
            <g key={label}>
              <rect x={x - 62} y={54} width={124} height={52} rx={12} className={label === "Policy" ? "node-back" : "node-step"} />
              <text x={x} y={85} textAnchor="middle" className="svg-label">{label}</text>
            </g>
          );
        })}
        <text x={470} y={150} textAnchor="middle" className="svg-caption">A denial at the policy step ends the path: the record shows why, and rollout is refused with PLAN_DENIED.</text>
      </svg>
      <figcaption>The model is not in this path. Policy is code, so the same spec always gets the same answer.</figcaption>
    </figure>
  );
}

/** Two kinds of call, two rules: reads may repeat, writes may not. */
export function ReadWriteFigure() {
  return (
    <figure className="card read-write" aria-label="Reads retry within a deadline; a write whose acknowledgement is lost is reported unknown">
      <div className="rw-col">
        <h3>Read (current state)</h3>
        <p>Transient errors are retried up to READ_RETRIES within one deadline. Exhausted: DEPENDENCY_UNAVAILABLE, nothing changed.</p>
        <span className="tag">safe to repeat</span>
      </div>
      <div className="rw-col">
        <h3>Write (apply)</h3>
        <p>One attempt. A deadline before the write is DEPENDENCY_TIMEOUT. A write that lands with a lost acknowledgement is UNKNOWN_REMOTE_OUTCOME, reconciled by reading.</p>
        <span className="tag warn">side effect may have happened</span>
      </div>
      <XCircle className="teal" size={18} aria-hidden="true" />
    </figure>
  );
}

export function Architecture() {
  return (
    <div className="architecture" aria-label="Four layers: edge, API, data and cluster">
      {[
        ["01", "Edge", "UI nginx proxies /api; only the UI is on the Ingress"],
        ["02", "API", "Scopes, policy gate, idempotent plans and rollouts"],
        ["03", "State", "PostgreSQL: plans, attempts and audit events"],
        ["04", "Cluster", "Adapter boundary; fixture here, live deferred"],
      ].map(([number, title, caption], index) => (
        <div className="arch-pair" key={number}>
          <div className={`arch-node node-${index}`}><span>{number}</span><strong>{title}</strong><small>{caption}</small></div>
          {index < 3 && <ArrowRight className="flow-arrow" size={18} />}
        </div>
      ))}
    </div>
  );
}

export default function Knowledge({ page, module, setModule }: {
  page: string; module: string; setModule: (module: string) => void;
}) {
  const [source, setSource] = useState("");
  const [sourceError, setSourceError] = useState("");

  useEffect(() => {
    if (page !== "Code Explained") return;
    setSourceError("");
    apiFetch<{ content: string }>(`/api/v1/source/${module}`)
      .then((body) => setSource(body.content))
      .catch((failure: unknown) => setSourceError(failure instanceof Error ? failure.message : "Could not load source"));
  }, [page, module]);

  return (
    <section className="fade-in">
      <div className="section-heading">
        <span className="eyebrow">KNOWLEDGE BASE / P43</span>
        <h1>{page}</h1>
        <p>How a workload is planned, checked, rolled out and explained on Kubernetes, and what the manifests do not prove.</p>
      </div>
      {page === "About this Project" && <>
        <article className="hero knowledge-hero">
          <div>
            <span className="pill">CHAPTER 34 / DEPLOYMENT</span>
            <h2>Declare it.<br />Check it.<br />Roll it out safely.</h2>
            <p>The platform API plans agent workloads against a deterministic policy, simulates autoscaling, and rolls out through an adapter that handles timeouts and lost acknowledgements. The Kubernetes manifests run the API with probes, limits, autoscaling, disruption budgets and a default-deny network.</p>
          </div>
          <Network size={100} strokeWidth={1} aria-hidden="true" />
        </article>
        <Architecture />
        <PlanFlow />
        <div className="knowledge-grid">
          <ReadWriteFigure />
          <article className="card"><Layers className="teal" /><h2>What the manifests prove</h2>
            <p>Probes exist, limits are set, containers run non-root with read-only roots, secrets are referenced rather than written, and a default-deny NetworkPolicy is present. The offline checker enforces each.</p></article>
        </div>
        <div className="knowledge-grid">
          <article className="card"><ShieldCheck className="teal" /><h2>Deny by default</h2>
            <p>A missing scope, an unpinned image, a reserved namespace or a single failed rule ends the plan. Nothing is allowed by omission.</p></article>
          <article className="card"><BookOpen className="teal" /><h2>Ownership stays with the tenant</h2>
            <p>Tenant comes from the API key. Another tenant's plan is reported as not found, and its rollouts are refused.</p></article>
          <article className="card"><CheckCircle2 className="teal" /><h2>What is not claimed</h2>
            <p>No live cluster was used. The topology is drawn from files, and Azure AKS, Helm lint and live rollouts are not verified here. docs/verification.md lists each gap.</p></article>
        </div>
      </>}
      {page === "Term Glossary" && <div className="glossary-grid">{glossary.map(([term, definition], index) =>
        <article className="card" key={term}><span className="term-number">{String(index + 1).padStart(2, "0")}</span>
          <h2>{term}</h2><p>{definition}</p></article>)}</div>}
      {page === "Tools & Frameworks" && <div className="tools-grid">{tools.map(([name, description, tag]) =>
        <article className="card tool-card" key={name}><span className="tag">{tag}</span><Layers size={24} className="teal" />
          <h2>{name}</h2><p>{description}</p></article>)}</div>}
      {page === "Code Explained" && <>
        <div className="card code-intro"><Code2 className="teal" /><div><h2>Read the code that is actually running</h2>
          <p>These are allowlisted backend modules, read from the API. Keys, environment files and configuration values are never exposed.</p></div></div>
        <div className="tabs" role="tablist" aria-label="Source modules">{sourceModules.map((name) =>
          <button key={name} role="tab" aria-selected={module === name} className={module === name ? "selected" : ""} onClick={() => setModule(name)}>{name}.py</button>)}</div>
        <div className="code-caption">{moduleCaptions[module]}</div>
        {sourceError && <div className="error-banner" role="alert">{sourceError}</div>}
        <pre className="source-code"><code>{source || "Loading source..."}</code></pre>
      </>}
    </section>
  );
}
