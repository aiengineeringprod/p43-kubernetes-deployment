import { useEffect, useState } from "react";
import { apiFetch } from "./api";
import { layoutTopology, shouldAnimate } from "./logic";
import { usePrefersReducedMotion } from "./usePrefersReducedMotion";
import type { ManifestCheck, Topology as TopologyView } from "./types";

const NODE_W = 150;
const NODE_H = 52;

function chips(detail: Record<string, unknown>): string[] {
  const out: string[] = [];
  if (detail.readinessProbe) out.push("readiness");
  if (detail.livenessProbe) out.push("liveness");
  if (detail.runAsNonRoot) out.push("non-root");
  if (detail.defaultDeny) out.push("default deny");
  if (detail.minReplicas !== undefined) out.push(`${detail.minReplicas}-${detail.maxReplicas} replicas`);
  if (detail.minAvailable !== undefined) out.push(`minAvailable ${String(detail.minAvailable)}`);
  if (detail.ready) out.push("ready");
  return out;
}

export default function Topology() {
  const reduced = usePrefersReducedMotion();
  const [topology, setTopology] = useState<TopologyView | null>(null);
  const [check, setCheck] = useState<ManifestCheck | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([apiFetch<TopologyView>("/api/v1/topology"), apiFetch<ManifestCheck>("/api/v1/manifests/check")])
      .then(([view, checks]) => { setTopology(view); setCheck(checks); })
      .catch((failure: unknown) => setError(failure instanceof Error ? failure.message : "Could not load the topology"));
  }, []);

  if (error) return <section className="fade-in"><div className="error-banner" role="alert">{error}</div></section>;
  if (!topology) return <section className="fade-in"><p>Loading the manifest diagram...</p></section>;

  const positions = layoutTopology(topology.nodes);
  const height = Math.max(...[...positions.values()].map((p) => p.y)) + 120;
  const animate = shouldAnimate(reduced);
  // The request path is drawn as packets; the other relations are static lines.
  const packetRelations = new Set(["routes host to", "routes traffic to", "runs"]);

  return (
    <section className="fade-in">
      <div className="section-heading">
        <span className="eyebrow">WORKSPACE / TOPOLOGY</span>
        <h1>Cluster Topology</h1>
        <p>Pods, Services, probes and scaling as the manifests describe them.</p>
      </div>
      <div className="notice" role="note"><strong>Diagram of the manifests, not a live cluster.</strong> {topology.note}</div>

      <figure className="card topology-figure" aria-label="Animated topology of the manifests">
        <svg viewBox={`0 0 960 ${height}`} role="img" aria-labelledby="topo-title">
          <title id="topo-title">Ingress routes to the UI Service, which proxies to the API Service, which routes to the API pods. HPA, PodDisruptionBudget and NetworkPolicy act on the Deployment.</title>
          {topology.edges.map((edge, index) => {
            const a = positions.get(edge.source);
            const b = positions.get(edge.target);
            if (!a || !b) return null;
            const x1 = a.x + NODE_W / 2, y1 = a.y + NODE_H / 2, x2 = b.x + NODE_W / 2, y2 = b.y + NODE_H / 2;
            const path = `M${x1} ${y1} L${x2} ${y2}`;
            return (
              <g key={`${edge.source}-${edge.target}-${index}`}>
                <path d={path} className={`topo-edge ${packetRelations.has(edge.relation) ? "chain" : "control"}`} />
                {animate && packetRelations.has(edge.relation) && (
                  <circle r={5} className="packet">
                    <animateMotion dur="2.6s" repeatCount="indefinite" begin={`${(index % 5) * 0.5}s`} path={path} />
                  </circle>
                )}
              </g>
            );
          })}
          {topology.nodes.map((node) => {
            const p = positions.get(node.id);
            if (!p) return null;
            const kindClass = node.kind.toLowerCase().replace(/[^a-z]/g, "");
            return (
              <g key={node.id} className={`topo-node kind-${kindClass}`} transform={`translate(${p.x} ${p.y})`}>
                <rect width={NODE_W} height={NODE_H} rx={12} />
                <text x={NODE_W / 2} y={21} textAnchor="middle" className="svg-label">{node.name.length > 18 ? `${node.name.slice(0, 17)}...` : node.name}</text>
                <text x={NODE_W / 2} y={38} textAnchor="middle" className="svg-caption">{node.kind}</text>
                {chips(node.detail).slice(0, 2).map((chip, chipIndex) => (
                  <text key={chip} x={NODE_W / 2} y={NODE_H + 14 + chipIndex * 13} textAnchor="middle" className="svg-chip">{chip}</text>
                ))}
              </g>
            );
          })}
        </svg>
        <figcaption>
          Solid packets follow the request path: Ingress, Service, Deployment, pod. Lines without packets are controls: HPA scales, PodDisruptionBudget limits drains, NetworkPolicy restricts traffic.
        </figcaption>
      </figure>

      <div className="knowledge-grid">
        <article className="card">
          <h2>Manifest checks</h2>
          {check && (
            <p><span className={`tag ${check.passed ? "" : "warn"}`}>{check.passed ? "passed" : "findings"}</span> {check.files.length} files, kinds: {check.kinds.join(", ")}</p>
          )}
          {check && check.findings.length > 0 && (
            <ul>{check.findings.map((finding, index) => <li key={index}><code>{finding.code}</code> {finding.file}: {finding.message}</li>)}</ul>
          )}
        </article>
        <article className="card">
          <h2>Scaling and disruption</h2>
          <p>The HPA holds 2 to 6 API replicas at 70 percent CPU. The PodDisruptionBudget keeps one API pod during drains. Both come from deploy/kubernetes.</p>
        </article>
      </div>
    </section>
  );
}
