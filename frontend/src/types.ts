export type Decision = "allow" | "deny";
export type RolloutOutcome = "applied" | "failed" | "unknown";
export type Scenario = "applied" | "timeout_before_apply" | "timeout_after_apply" | "transient_read_error";

export interface Violation { code: string; field: string; message: string }

export interface PlanView {
  plan_id: string;
  policy_version: string;
  decision: Decision;
  service: string;
  namespace: string;
  replicas: number;
  caller: string;
  purpose: string;
  correlation_id: string;
  violations: Violation[];
  request_id: string;
  created_at: string;
}

export interface PlanList { items: PlanView[] }

export interface RolloutView {
  rollout_id: string;
  plan_id: string;
  outcome: RolloutOutcome;
  error_code: string | null;
  scenario: string;
  read_attempts: number;
  wrote: boolean;
  deadline_ms: number;
  detail: string;
  request_id: string;
  created_at: string;
}

export interface RolloutList { items: RolloutView[] }

export interface ScalingTick {
  tick: number;
  metric_percent: number;
  current: number;
  recommended: number;
  applied: number;
  action: "scale_up" | "scale_down" | "hold";
}

export interface ScalingSim { policy_version: string; ticks: ScalingTick[]; final_replicas: number }

export interface TopologyNode { id: string; kind: string; name: string; detail: Record<string, unknown> }
export interface TopologyEdge { source: string; target: string; relation: string }
export interface Topology {
  source: "manifests";
  live_cluster: false;
  note: string;
  nodes: TopologyNode[];
  edges: TopologyEdge[];
}

export interface ManifestFinding { code: string; file: string; message: string }
export interface ManifestCheck { files: string[]; kinds: string[]; findings: ManifestFinding[]; passed: boolean }
export interface SourceView { module: string; path: string; language: string; lines: number; content: string }
export interface SpanView { name: string; trace_id: string; span_id: string; duration_ms: number; attributes: Record<string, string | number | boolean> }
export interface SpanList { items: SpanView[] }

export interface ApiError { error: { code: string; message: string }; request_id: string }
