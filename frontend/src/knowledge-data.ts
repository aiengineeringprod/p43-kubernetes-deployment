export const glossary: [string, string][] = [
  ["Desired state", "The replica count, image, probes and limits a manifest declares. Kubernetes continually works to make the running state match it."],
  ["Digest pin", "An image reference ending in @sha256:<digest>. It names exact content, so a re-pushed tag cannot change what runs. This platform refuses tags."],
  ["Policy gate", "A deterministic check that runs before any plan is recorded as allowed. It never asks a model whether a plan looks fine."],
  ["Readiness probe", "A check that decides whether a pod receives Service traffic. A failing readiness probe removes the pod from load balancing without restarting it."],
  ["Liveness probe", "A check that decides whether a container is hung. A failing liveness probe makes the kubelet restart the container."],
  ["Horizontal Pod Autoscaler", "A controller that changes the replica count from an observed metric, here CPU utilisation, using a target percentage."],
  ["Stabilisation window", "A period in which scale-down uses the highest recent recommendation. It stops a brief dip from shrinking the fleet."],
  ["PodDisruptionBudget", "A limit on voluntary evictions, such as node drains. minAvailable keeps that many pods running while others are moved."],
  ["NetworkPolicy", "A rule about which pods may send or receive traffic. Once a pod is selected, traffic not named by an allow rule is dropped."],
  ["Default deny", "A NetworkPolicy that selects every pod with no allow rules, so the allow rules that follow are the only paths."],
  ["secretKeyRef", "A reference from a container environment variable to one key in a Secret. The value is not written in the manifest."],
  ["Ingress", "The entry point that routes external HTTP(S) to a Service. Here it routes only to the UI."],
  ["Idempotency-Key", "A caller-chosen key for a mutation. The same key with the same body replays the stored result; the same key with a different body is a conflict."],
  ["Deadline budget", "The total time a call may take. A step that cannot finish inside the budget is cut off, so the caller gets an answer on time."],
  ["Bounded retry", "A fixed number of retries, used only for reads. A write is never retried, because a retry could apply it twice."],
  ["Unknown remote outcome", "A write whose acknowledgement was lost or late. It may have landed, so the platform reports unknown rather than failed and asks for reconciliation."],
  ["Reconciliation", "Reading the real state after an unknown outcome and deciding what to do. The rollout list in this app is the reconciliation view."],
  ["Topology diagram", "A picture derived from the manifest files. It shows the intended shape of the system, not the state of a running cluster."],
];

export const tools: [string, string, string][] = [
  ["Kubernetes manifests", "Deployment, Service, Ingress, HPA, PodDisruptionBudget, NetworkPolicy, ConfigMap, Secret, one kind per file in deploy/kubernetes.", "Platform"],
  ["Helm chart", "The same resources as templates in deploy/helm/p43-agent-platform, with values for image digests, scaling and the ingress host.", "Packaging"],
  ["kubeconform or kubectl dry-run", "Schema checks for manifests. This project ships a Python schema and policy check; see docs/verification.md for what was run here.", "Validation"],
  ["FastAPI and Uvicorn", "The HTTP host. The app factory, dependency-based scopes and the error envelope are defined in the backend.", "Runtime"],
  ["Pydantic v2", "Contracts with extra fields forbidden, so an unexpected tenant or policy field is a validation error.", "Contracts"],
  ["SQLAlchemy 2 async and asyncpg", "Tenant-scoped plans, rollout attempts and the audit trail, with unique idempotency constraints.", "Data"],
  ["PostgreSQL", "Durable state. Compose runs PostgreSQL 16; the native check used PostgreSQL 17 on port 55467.", "Data"],
  ["Prometheus client", "Counters for plans, violations, rollouts and cluster read retries, plus a latency histogram. Read at /metrics.", "Observability"],
  ["OpenTelemetry SDK", "Spans for ingress, policy, rollout reads and writes, and persistence. Kept in memory and read at the traces endpoint.", "Observability"],
  ["nginx (unprivileged)", "Serves the UI and proxies /api to the internal API, adding the UI's key so the browser never holds it.", "Edge"],
  ["React 18, Vite and TypeScript", "The planner, the animated topology, the scaling simulator and the Knowledge Base.", "Frontend"],
  ["Playwright", "Captures the screenshots and runs the end-to-end smoke test against the running UI.", "Testing"],
];

export const trackNames = [
  "Deployment specs and policy",
  "Probes, scaling and disruption",
  "Network and secrets",
  "Failures, rollouts and observability",
] as const;

export type Question = { prompt: string; options: string[]; correct: number; explanation: string };

export const quizzes: Record<string, Question[]> = {
  "Deployment specs and policy": [
    {
      prompt: "Why does the policy require an image pinned by digest rather than a tag such as latest?",
      options: ["Digests are shorter to type", "A digest names exact content, so a re-pushed tag cannot change what runs", "Tags are not allowed by Kubernetes", "Digests make the pod start faster"],
      correct: 1,
      explanation: "A tag is a movable pointer. A digest is a content hash, so the plan and the running image are the same bytes.",
    },
    {
      prompt: "A request body carries a tenant_id field. What happens?",
      options: ["The body value overrides the API key tenant", "The request is refused with a validation error, because tenant comes only from the key", "The tenant is ignored silently", "The plan is allowed in the default tenant"],
      correct: 1,
      explanation: "The contract forbids unknown fields, and tenant identity is taken from the authenticated key. Trusting a body field would let a caller pick another tenant.",
    },
    {
      prompt: "A plan has one violation and seven passing rules. What is the decision?",
      options: ["Allow, because most rules pass", "Deny, because any violation denies the plan", "Allow with a warning", "Hold for a human to decide later"],
      correct: 1,
      explanation: "The gate is all-or-nothing. A single failed rule denies the plan, and a denied plan cannot roll out.",
    },
    {
      prompt: "Why is the policy plain deterministic code rather than a model's judgement?",
      options: ["Models cannot read JSON", "The same input always gives the same decision, and the rules can be read, tested and audited", "Models are always slower", "Code is cheaper to host"],
      correct: 1,
      explanation: "Model output varies between runs. Policy must be repeatable, reviewable and covered by tests, so it stays in code.",
    },
    {
      prompt: "What does LIMIT_BELOW_REQUEST protect against?",
      options: ["Slow image pulls", "A limit lower than its request, which the scheduler and kubelet cannot honour consistently", "Too many replicas", "Expired certificates"],
      correct: 1,
      explanation: "A request reserves capacity and a limit caps use. A limit below the request is contradictory, so the spec is refused.",
    },
    {
      prompt: "Why are kube-system and default refused as target namespaces?",
      options: ["They are too small", "Cluster-critical workloads live there, and application workloads must not share that blast radius", "They cannot run containers", "They use a different DNS"],
      correct: 1,
      explanation: "Keeping application workloads out of system namespaces limits what a bad deployment can affect.",
    },
    {
      prompt: "What is policy_version for, on every plan?",
      options: ["Choosing a theme", "Tying each decision to the rule set in force when it was made, so an audit can replay it", "Routing traffic between versions", "Counting API calls"],
      correct: 1,
      explanation: "When rules change, the recorded version shows which rules judged each plan. That is the basis of an audit trail.",
    },
  ],
  "Probes, scaling and disruption": [
    {
      prompt: "Which probe decides whether a pod receives traffic from a Service?",
      options: ["Liveness", "Readiness", "Startup only", "The HPA"],
      correct: 1,
      explanation: "Readiness gates traffic. A failing readiness probe removes the pod from endpoints without restarting it.",
    },
    {
      prompt: "What happens when a liveness probe fails repeatedly?",
      options: ["The pod is removed from the Service only", "The kubelet restarts the container", "The HPA adds a replica", "Nothing; it is informational"],
      correct: 1,
      explanation: "Liveness detects a hung process. Restarting is the remedy, which is why liveness should never test a dependency that is only temporarily down.",
    },
    {
      prompt: "Two replicas run at 140 percent CPU against a 70 percent target. What does the HPA recommend?",
      options: ["Two", "Three", "Four", "Seven"],
      correct: 2,
      explanation: "desired = ceil(current x observed / target) = ceil(2 x 140 / 70) = 4.",
    },
    {
      prompt: "Why does the HPA hold the replica count inside a tolerance band around the target?",
      options: ["To save memory", "To stop the count flapping when the metric hovers near the target", "Because the metric cannot be measured precisely", "To match the PodDisruptionBudget"],
      correct: 1,
      explanation: "Within about ten percent of the target, changing replicas would only add churn. The simulator applies the same band.",
    },
    {
      prompt: "What does the scale-down stabilisation window do?",
      options: ["Delays scale-up", "Uses the highest recent recommendation for scale-down, so a brief dip does not shrink the fleet", "Stops all scaling for an hour", "Caps memory use"],
      correct: 1,
      explanation: "Scale-up is immediate. Scale-down waits until the whole window agrees, which avoids removing capacity that is needed again a minute later.",
    },
    {
      prompt: "A PodDisruptionBudget has minAvailable equal to min_replicas. What does a node drain do?",
      options: ["It drains freely", "It is blocked, because no voluntary eviction can keep the minimum", "It doubles the replicas", "It restarts the node"],
      correct: 1,
      explanation: "With minAvailable equal to the replica floor, no pod can be evicted voluntarily. The policy refuses this with PDB_BLOCKS_ALL_EVICTIONS.",
    },
    {
      prompt: "Why does a production namespace need at least two replicas in the policy?",
      options: ["Two is the Kubernetes default", "One replica means any restart or drain takes the service down", "HPA requires two", "Two reduces the image size"],
      correct: 1,
      explanation: "A single replica has no capacity while it restarts or moves. The policy refuses that shape for prefixed production namespaces.",
    },
  ],
  "Network and secrets": [
    {
      prompt: "What does a default-deny NetworkPolicy do?",
      options: ["Allows everything and logs it", "Drops any traffic the selected pods' allow rules do not name", "Encrypts traffic", "Blocks only ingress from the internet"],
      correct: 1,
      explanation: "Once selected, a pod accepts and sends only the traffic that an allow rule names. Everything else is dropped.",
    },
    {
      prompt: "Why do manifests reference secrets with secretKeyRef instead of an env value?",
      options: ["It is faster", "The value stays out of git and the cluster, and rotation does not change the manifest", "Kubernetes requires it", "It makes the pod larger"],
      correct: 1,
      explanation: "A reference names the Secret and key. Values are created out of band and can rotate without editing the manifest.",
    },
    {
      prompt: "The repository ships a Secret manifest with no data. Why?",
      options: ["It is a mistake", "It declares the name and expected keys for reviewers, while values never enter git", "Secrets cannot have data", "Helm needs an empty file"],
      correct: 1,
      explanation: "The manifest documents the contract. The values come from External Secrets, a CSI driver or an operator command.",
    },
    {
      prompt: "Why is only the UI exposed through the Ingress?",
      options: ["The API is slower", "A smaller public surface: the API is reachable only through the UI's proxy on the internal network", "The Ingress cannot route to two Services", "The API uses UDP"],
      correct: 1,
      explanation: "Each exposed port is attack surface. Keeping the API internal leaves one front door to harden.",
    },
    {
      prompt: "Why does the egress policy allow DNS explicitly?",
      options: ["DNS is free", "A default-deny policy would otherwise block name resolution, which breaks every connection by name", "DNS uses HTTPS", "The API needs DNS for its own code"],
      correct: 1,
      explanation: "Name lookups are egress traffic. Without an explicit allow to kube-system DNS, pods cannot find services by name.",
    },
    {
      prompt: "Why narrow the database egress to an ipBlock for the private endpoint subnet?",
      options: ["To improve speed", "So the API can reach the database and nothing else on the database port", "Because databases only accept one IP", "To avoid TLS"],
      correct: 1,
      explanation: "Least privilege applies to the network path as well as to identities. The rule names the subnet and the port.",
    },
    {
      prompt: "What is the main limitation of the UI injecting its own API key?",
      options: ["It is slow", "Any browser that can reach the UI acts with the operator's rights, so production needs per-user authentication", "It breaks Swagger", "The key expires daily"],
      correct: 1,
      explanation: "The browser never holds the key, but the proxy grants it to every visitor. That is a deliberate learning-project trade-off, recorded in the threat model.",
    },
  ],
  "Failures, rollouts and observability": [
    {
      prompt: "A deadline passes before the write is sent. What is the outcome and what can the caller do?",
      options: ["Unknown; reconcile first", "Failed with DEPENDENCY_TIMEOUT and nothing changed; retry with the same key", "Applied; no action needed", "Denied by policy"],
      correct: 1,
      explanation: "No write happened, so a retry is safe. Reusing the Idempotency-Key keeps the attempt single.",
    },
    {
      prompt: "The write lands but its acknowledgement misses the deadline. What is the correct response?",
      options: ["Retry the write immediately", "Report unknown with UNKNOWN_REMOTE_OUTCOME and reconcile by reading state", "Mark the plan denied", "Delete the Deployment"],
      correct: 1,
      explanation: "The change may already exist. A blind retry could apply it twice, so the platform reads state before any further action.",
    },
    {
      prompt: "Why are reads retried but writes never retried?",
      options: ["Reads are faster", "Reads are safe to repeat; a write may already have landed, so a retry can duplicate it", "Writes cannot fail", "The policy forbids retries"],
      correct: 1,
      explanation: "Idempotent reads can repeat harmlessly. A write needs an idempotency key and reconciliation, not a silent retry.",
    },
    {
      prompt: "The same Idempotency-Key is sent with a different body. What should happen?",
      options: ["Replay the first response", "Refuse with 409 IDEMPOTENCY_CONFLICT", "Apply the new body", "Accept it silently"],
      correct: 1,
      explanation: "A key names one intended action. Reusing it for a different action is a client error that must not replay or apply anything.",
    },
    {
      prompt: "Why does another tenant's plan return 404 rather than 403?",
      options: ["403 is not implemented", "A 404 does not reveal that the plan exists for someone else", "404 is faster", "The plan is deleted for other tenants"],
      correct: 1,
      explanation: "Distinguishing 403 would confirm that the ID exists. Returning 404 keeps existence private across tenants.",
    },
    {
      prompt: "The database is down, so /health/ready fails. What should Kubernetes do?",
      options: ["Restart the pod", "Stop sending it traffic until readiness passes again", "Delete the Service", "Scale to zero"],
      correct: 1,
      explanation: "Readiness failure withholds traffic. Restarting would not fix a database outage and would add churn.",
    },
    {
      prompt: "Which metric counts bounded read retries against the cluster adapter?",
      options: ["p43_plans_total", "p43_cluster_read_retries_total", "p43_request_seconds", "p43_policy_violations_total"],
      correct: 1,
      explanation: "Each retried read increments the retries counter, so retry rates are visible on the metrics endpoint.",
    },
  ],
};
