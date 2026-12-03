import { describe, expect, it } from "vitest";
import { DEFAULT_FORM, buildPlanBody, decisionHeadline, layoutTopology, polylinePoints, shouldAnimate, violationCodes } from "./logic";

describe("buildPlanBody", () => {
  it("sends secret references for secret rows and literals for the rest", () => {
    const body = buildPlanBody(DEFAULT_FORM) as { spec: { env: Array<Record<string, string>> } };
    expect(body.spec.env).toContainEqual({ name: "DB_PASSWORD", secret_ref: "agent-db/password" });
    expect(body.spec.env).toContainEqual({ name: "LOG_LEVEL", value: "info" });
  });

  it("sends a literal for a secret-like name so the policy can refuse it", () => {
    const form = { ...DEFAULT_FORM, envRows: [{ name: "DB_PASSWORD", source: "literal" as const, value: "x" }] };
    const body = buildPlanBody(form) as { spec: { env: Array<Record<string, string>> } };
    expect(body.spec.env).toEqual([{ name: "DB_PASSWORD", value: "x" }]);
  });

  it("converts numeric fields and never includes tenant", () => {
    const body = buildPlanBody({ ...DEFAULT_FORM, replicas: "3" as unknown as number }) as Record<string, unknown> & { spec: { replicas: number } };
    expect(body.spec.replicas).toBe(3);
    expect(JSON.stringify(body)).not.toContain("tenant");
  });

  it("drops blank environment rows", () => {
    const form = { ...DEFAULT_FORM, envRows: [{ name: "  ", source: "literal" as const, value: "x" }] };
    expect((buildPlanBody(form) as { spec: { env: unknown[] } }).spec.env).toEqual([]);
  });
});

describe("decision helpers", () => {
  it("lists distinct violation codes in order", () => {
    const codes = violationCodes([
      { code: "IMAGE_NOT_PINNED", field: "image", message: "" },
      { code: "PROBE_MISSING", field: "probes", message: "" },
      { code: "IMAGE_NOT_PINNED", field: "image", message: "" },
    ]);
    expect(codes).toEqual(["IMAGE_NOT_PINNED", "PROBE_MISSING"]);
  });

  it("explains an allow and a deny in plain words", () => {
    expect(decisionHeadline({ decision: "allow", violations: [] })).toContain("Allowed");
    expect(decisionHeadline({ decision: "deny", violations: [{ code: "X", field: "", message: "" }] })).toContain("1 policy violation.");
  });
});

describe("topology layout and charts", () => {
  it("places ingress left of the service and the deployment", () => {
    const positions = layoutTopology([
      { id: "Deployment/agent-api", kind: "Deployment", name: "agent-api", detail: {} },
      { id: "Ingress/agent-platform", kind: "Ingress", name: "agent-platform", detail: {} },
      { id: "Service/agent-api", kind: "Service", name: "agent-api", detail: {} },
    ]);
    expect(positions.get("Ingress/agent-platform")!.x).toBeLessThan(positions.get("Service/agent-api")!.x);
    expect(positions.get("Service/agent-api")!.x).toBeLessThan(positions.get("Deployment/agent-api")!.x);
  });

  it("stacks nodes in the same column without overlap", () => {
    const positions = layoutTopology([
      { id: "Pod/a-0", kind: "Pod", name: "a-0", detail: {} },
      { id: "Pod/a-1", kind: "Pod", name: "a-1", detail: {} },
    ]);
    expect(positions.get("Pod/a-1")!.y).toBeGreaterThan(positions.get("Pod/a-0")!.y);
  });

  it("clamps chart values into the box", () => {
    expect(polylinePoints([0, 500], 100, 50, 100)).toBe("0.0,50.0 100.0,0.0");
    expect(polylinePoints([], 100, 50, 100)).toBe("");
  });

  it("turns animation off under reduced motion", () => {
    expect(shouldAnimate(true)).toBe(false);
    expect(shouldAnimate(false)).toBe(true);
  });
});
