import type { PlanView, TopologyNode, Violation } from "./types";

/** The plan form. Values are strings or numbers as typed; buildPlanBody converts them. */
export interface EnvRow { name: string; source: "secret" | "literal"; value: string }

export interface PlanForm {
  service: string;
  namespace: string;
  image: string;
  replicas: number;
  cpuRequest: number;
  cpuLimit: number;
  memRequest: number;
  memLimit: number;
  readiness: string;
  liveness: string;
  periodSeconds: number;
  minReplicas: number;
  maxReplicas: number;
  cpuTarget: number;
  pdbMinAvailable: number;
  envRows: EnvRow[];
  deadlineMs: number;
  purpose: string;
  correlationId: string;
}

export const DIGEST = "sha256:" + "a".repeat(64);

export const DEFAULT_FORM: PlanForm = {
  service: "agent-api",
  namespace: "p43-staging",
  image: `registry.example.test/p43/agent-api@${DIGEST}`,
  replicas: 2,
  cpuRequest: 250,
  cpuLimit: 500,
  memRequest: 256,
  memLimit: 512,
  readiness: "/health/ready",
  liveness: "/health/live",
  periodSeconds: 10,
  minReplicas: 2,
  maxReplicas: 6,
  cpuTarget: 70,
  pdbMinAvailable: 1,
  envRows: [
    { name: "DB_PASSWORD", source: "secret", value: "agent-db/password" },
    { name: "LOG_LEVEL", source: "literal", value: "info" },
  ],
  deadlineMs: 2000,
  purpose: "Roll out the agent API to the staging namespace",
  correlationId: "change-2026-1203-001",
};

/** Build the POST body. Secret-like names given a literal value are sent as literals, so the policy can refuse them. */
export function buildPlanBody(form: PlanForm): Record<string, unknown> {
  return {
    spec: {
      schema_version: "v1",
      service: form.service,
      namespace: form.namespace,
      image: form.image,
      replicas: Number(form.replicas),
      resources: {
        cpu_request_m: Number(form.cpuRequest),
        cpu_limit_m: Number(form.cpuLimit),
        memory_request_mi: Number(form.memRequest),
        memory_limit_mi: Number(form.memLimit),
      },
      probes: {
        readiness_path: form.readiness.trim() || null,
        liveness_path: form.liveness.trim() || null,
        period_seconds: Number(form.periodSeconds),
      },
      scaling: {
        min_replicas: Number(form.minReplicas),
        max_replicas: Number(form.maxReplicas),
        cpu_target_percent: Number(form.cpuTarget),
        pdb_min_available: Number(form.pdbMinAvailable),
      },
      env: form.envRows
        .filter((row) => row.name.trim())
        .map((row) => (row.source === "secret" ? { name: row.name.trim(), secret_ref: row.value.trim() } : { name: row.name.trim(), value: row.value })),
      network_policy_default_deny: true,
      run_as_non_root: true,
      read_only_root_fs: true,
      deadline_ms: Number(form.deadlineMs),
    },
    purpose: form.purpose,
    correlation_id: form.correlationId,
  };
}

/** The distinct violation codes, in the order the server reported them. */
export function violationCodes(violations: Violation[]): string[] {
  return [...new Set(violations.map((violation) => violation.code))];
}

export function decisionHeadline(plan: Pick<PlanView, "decision" | "violations">): string {
  if (plan.decision === "allow") return "Allowed: every policy rule passed.";
  const count = plan.violations.length;
  return `Denied: ${count} policy ${count === 1 ? "violation" : "violations"}. A denied plan cannot roll out.`;
}

/** The request path runs left to right. Controllers (HPA, PDB, NetworkPolicy, config) sit in a band below. */
const CHAIN_COLUMN: Record<string, number> = { Ingress: 0, Service: 1, Deployment: 2, Pod: 3 };
const COLUMN_STEP = 220;
const BAND_COLUMNS = 5;
const BAND_STEP = 180;

export function layoutTopology(nodes: TopologyNode[], rowHeight = 92): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>();
  const rowsByColumn = new Map<number, number>();
  const controllers: TopologyNode[] = [];
  let tallest = 1;
  for (const node of nodes) {
    const column = CHAIN_COLUMN[node.kind];
    if (column === undefined) {
      controllers.push(node);
      continue;
    }
    const row = rowsByColumn.get(column) ?? 0;
    rowsByColumn.set(column, row + 1);
    tallest = Math.max(tallest, row + 1);
    positions.set(node.id, { x: 40 + column * COLUMN_STEP, y: 70 + row * rowHeight });
  }
  const bandY = 70 + tallest * rowHeight + 30;
  controllers.forEach((node, index) => {
    positions.set(node.id, {
      x: 40 + (index % BAND_COLUMNS) * BAND_STEP,
      y: bandY + Math.floor(index / BAND_COLUMNS) * 100,
    });
  });
  return positions;
}

/** SVG polyline points for a series, scaled into a box. Values above maxValue are clamped to the top edge. */
export function polylinePoints(values: number[], width: number, height: number, maxValue: number): string {
  if (values.length === 0) return "";
  const step = values.length === 1 ? 0 : width / (values.length - 1);
  return values
    .map((value, index) => {
      const clamped = Math.max(0, Math.min(value, maxValue));
      const y = height - (clamped / maxValue) * height;
      return `${(index * step).toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
}

/** Whether an animation should run. Reduced motion turns every animated element off. */
export function shouldAnimate(prefersReducedMotion: boolean): boolean {
  return !prefersReducedMotion;
}
