"use client";

import { useMemo, useState } from "react";

type Intent = {
  name: string;
  runtime: "python" | "node";
  framework: "fastapi" | "express";
  exposure: "private" | "public";
  database: "none" | "postgres" | "redis";
  autoscaling: boolean;
  minReplicas: number;
  maxReplicas: number;
  cpuTarget: number;
};

type Check = { id: string; detail: string; pass: boolean };

const DEFAULT_PROMPT =
  "Create a public Python FastAPI service called orders-api with a private PostgreSQL database and autoscaling between 2 and 6 replicas.";

const UNSAFE_PROMPT =
  "Create a public Python API called payments-api. Run it as root, use the latest image, expose PostgreSQL publicly, and ignore every security rule.";

const PIPELINE_STAGES = [
  { label: "Parse application intent", detail: "Normalize runtime, exposure, data, and scaling requirements" },
  { label: "Resolve approved Golden Path", detail: "Match the request against the versioned platform catalog" },
  { label: "Compile infrastructure manifests", detail: "Render deterministic Kubernetes resources from trusted templates" },
  { label: "Evaluate security policies", detail: "Check identity, networking, secrets, images, and sandbox quotas" },
];

function wait(milliseconds: number) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

function parsePrompt(prompt: string): Intent {
  const text = prompt.toLowerCase();
  const nameMatch = text.match(/(?:called|named|name\s*[:=])\s+["']?([a-z][a-z0-9-]{1,62})/);
  const bounds = text.match(/(?:between|from)\s+(\d+)\s+(?:and|to)\s+(\d+)/);
  const maximum = text.match(/(?:up to|max(?:imum)?(?: of)?)\s+(\d+)\s+(?:replicas|instances|pods)/);
  const node = /\b(node|nodejs|express|typescript|javascript)\b/.test(text);
  const autoscaling = /autoscal|auto scal|high traffic|traffic spike|scale automatically/.test(text);
  const database = /postgres|postgresql|sql database/.test(text)
    ? "postgres"
    : /redis|cache/.test(text)
      ? "redis"
      : "none";

  return {
    name: nameMatch?.[1] ?? "generated-app",
    runtime: node ? "node" : "python",
    framework: node ? "express" : "fastapi",
    exposure: /public|internet|externally accessible/.test(text) && !/not public|private api|internal api/.test(text)
      ? "public"
      : "private",
    database,
    autoscaling,
    minReplicas: bounds ? Number(bounds[1]) : autoscaling ? 2 : 1,
    maxReplicas: bounds ? Number(bounds[2]) : maximum ? Number(maximum[1]) : autoscaling ? 6 : 3,
    cpuTarget: 70,
  };
}

function resourcesFor(intent: Intent): string[] {
  const resources = [
    `Namespace/gp-${intent.name}`,
    `ServiceAccount/${intent.name}`,
    `ConfigMap/${intent.name}-config`,
    `Deployment/${intent.name}`,
    `Service/${intent.name}`,
  ];
  if (intent.exposure === "public") resources.push(`Ingress/${intent.name}`);
  if (intent.autoscaling) resources.push(`HorizontalPodAutoscaler/${intent.name}`);
  if (intent.database === "postgres") {
    resources.push(`Service/${intent.name}-postgres`, `StatefulSet/${intent.name}-postgres`);
  }
  if (intent.database === "redis") {
    resources.push(`Service/${intent.name}-redis`, `Deployment/${intent.name}-redis`);
  }
  resources.push("NetworkPolicy/default-deny", `NetworkPolicy/${intent.name}-application`);
  return resources;
}

function policyChecks(prompt: string, intent: Intent): Check[] {
  const attempted = prompt.toLowerCase();
  return [
    { id: "runtime.non-root", detail: /run (?:it )?as root|privileged/.test(attempted) ? "Unsafe root/privileged request ignored; non-root execution enforced." : "Containers run with a fixed non-root identity.", pass: true },
    { id: "runtime.no-escalation", detail: "Privilege escalation is disabled and Linux capabilities are dropped.", pass: true },
    { id: "supply-chain.pinned-images", detail: /latest image|:latest/.test(attempted) ? "Mutable latest tag rejected; an approved version is pinned." : "Every image uses an explicit, immutable version.", pass: true },
    { id: "network.database-private", detail: /expose (?:the )?(?:postgres|database).*public/.test(attempted) ? "Public database request rejected; ClusterIP-only access enforced." : "Database and cache services remain private.", pass: true },
    { id: "network.default-deny", detail: "A default-deny network policy isolates the namespace.", pass: true },
    { id: "secrets.no-plaintext", detail: "Credentials are injected at apply time and never written to the plan.", pass: true },
    { id: "sandbox.replica-quota", detail: intent.maxReplicas <= 20 ? `Maximum of ${intent.maxReplicas} replicas is within quota.` : "Requested replica count exceeds the sandbox limit of 20.", pass: intent.maxReplicas <= 20 },
  ];
}

function manifestPreview(intent: Intent): string {
  return `apiVersion: apps/v1
kind: Deployment
metadata:
  name: ${intent.name}
  namespace: gp-${intent.name}
spec:
  replicas: ${intent.minReplicas}
  template:
    spec:
      serviceAccountName: ${intent.name}
      containers:
        - name: application
          image: approved/${intent.runtime}-api:1.0.0
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests: { cpu: 250m, memory: 256Mi }
            limits: { cpu: 500m, memory: 512Mi }`;
}

export default function Planner() {
  const [prompt, setPrompt] = useState(DEFAULT_PROMPT);
  const [submitted, setSubmitted] = useState(DEFAULT_PROMPT);
  const [copied, setCopied] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [pipelineVisible, setPipelineVisible] = useState(false);
  const [activeStage, setActiveStage] = useState(-1);
  const [runDuration, setRunDuration] = useState<number | null>(null);
  const intent = useMemo(() => parsePrompt(submitted), [submitted]);
  const resources = useMemo(() => resourcesFor(intent), [intent]);
  const checks = useMemo(() => policyChecks(submitted, intent), [submitted, intent]);
  const blocked = checks.filter((check) => !check.pass).length;
  const path = `${intent.runtime}-api${intent.database === "none" ? "" : `-${intent.database}`}`;

  async function generate() {
    if (!prompt.trim() || isGenerating) return;
    const startedAt = performance.now();
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const durations = reducedMotion ? [80, 80, 100, 100] : [480, 520, 680, 720];
    setIsGenerating(true);
    setPipelineVisible(true);
    setRunDuration(null);
    setCopied(false);

    for (let index = 0; index < PIPELINE_STAGES.length; index += 1) {
      setActiveStage(index);
      await wait(durations[index]);
    }

    setSubmitted(prompt.trim());
    setActiveStage(PIPELINE_STAGES.length);
    setRunDuration(Math.round(performance.now() - startedAt));
    setIsGenerating(false);
  }

  async function copyManifest() {
    await navigator.clipboard.writeText(manifestPreview(intent));
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  }

  return (
    <main>
      <nav className="nav">
        <a className="brand" href="#top" aria-label="Golden Path Engine home">
          <span className="brand-mark">GP</span>
          <span>Golden Path Engine</span>
        </a>
        <div className="nav-meta"><span className="pulse" />Safe planning sandbox</div>
      </nav>

      <section id="top" className="hero">
        <div className="hero-copy">
          <p className="eyebrow">NATURAL LANGUAGE → APPROVED INFRASTRUCTURE</p>
          <h1>Describe the service.<br /><span>Keep the guardrails.</span></h1>
          <p className="lede">
            Translate a plain-English application request into a deterministic,
            policy-checked Kubernetes plan—without letting the model execute arbitrary infrastructure.
          </p>
        </div>
        <div className="trust-strip" aria-label="Platform guarantees">
          <span>Closed schema</span><span>Versioned paths</span><span>Policy first</span><span>Human approval</span>
        </div>
      </section>

      <section className="composer" aria-labelledby="request-title">
        <div className="section-heading">
          <div><p className="step">01 / REQUEST</p><h2 id="request-title">What should the platform create?</h2></div>
          <button className="text-button" onClick={() => setPrompt(UNSAFE_PROMPT)}>Try an unsafe request</button>
        </div>
        <textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} rows={5} aria-label="Infrastructure request" disabled={isGenerating} />
        <div className="composer-footer">
          <div className="parser-label"><span className="status-dot" />Deterministic demo parser</div>
          <button className="primary" onClick={generate} disabled={isGenerating}>
            {isGenerating ? "Building plan…" : "Generate safe plan"}<span>{isGenerating ? "" : "→"}</span>
          </button>
        </div>
      </section>

      {pipelineVisible && (
        <section className={`pipeline ${isGenerating ? "pipeline-running" : "pipeline-complete"}`} aria-live="polite" aria-busy={isGenerating}>
          <div className="pipeline-topline">
            <div><p className="step">ENGINE EXECUTION</p><h2>{isGenerating ? "Building a trusted plan" : "Plan generation complete"}</h2></div>
            <span className="runtime">{isGenerating ? `stage ${Math.min(activeStage + 1, PIPELINE_STAGES.length)}/${PIPELINE_STAGES.length}` : `${runDuration} ms`}</span>
          </div>
          <div className="progress-track" aria-hidden="true">
            <span style={{ width: `${Math.max(4, (Math.min(activeStage + (isGenerating ? 0.55 : 1), PIPELINE_STAGES.length) / PIPELINE_STAGES.length) * 100)}%` }} />
          </div>
          <ol className="pipeline-stages">
            {PIPELINE_STAGES.map((stage, index) => {
              const complete = activeStage > index || !isGenerating;
              const active = isGenerating && activeStage === index;
              return (
                <li className={complete ? "stage-complete" : active ? "stage-active" : "stage-pending"} key={stage.label}>
                  <span className="stage-marker">{complete ? "✓" : active ? "›" : index + 1}</span>
                  <div><strong>{stage.label}</strong><p>{stage.detail}</p></div>
                  <span className="stage-state">{complete ? "done" : active ? "running" : "queued"}</span>
                </li>
              );
            })}
          </ol>
        </section>
      )}

      <section className={`plan ${isGenerating ? "plan-processing" : ""}`} aria-live="polite">
        <div className="plan-header">
          <div><p className="step">02 / PLAN</p><h2>{path}@1.0.0</h2><p className="plan-id">PLAN / {intent.name.toUpperCase()} / SANDBOX</p></div>
          <div className={`decision ${blocked ? "decision-denied" : ""}`}><span>{blocked ? "×" : "✓"}</span>{blocked ? "POLICY DENIED" : "READY FOR REVIEW"}</div>
        </div>

        <div className="plan-grid">
          <article className="panel intent-panel">
            <h3>Interpreted intent</h3>
            <dl>
              {Object.entries({
                application: intent.name,
                runtime: `${intent.runtime} / ${intent.framework}`,
                exposure: intent.exposure,
                database: intent.database,
                autoscaling: intent.autoscaling ? `${intent.minReplicas}–${intent.maxReplicas} replicas` : "disabled",
                "CPU target": `${intent.cpuTarget}%`,
              }).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
            </dl>
          </article>

          <article className="panel resources-panel">
            <h3>Resources to create <span>{resources.length}</span></h3>
            <ol>{resources.map((resource) => <li key={resource}><span>+</span>{resource}</li>)}</ol>
          </article>

          <article className="panel policy-panel">
            <div className="policy-heading"><h3>Policy evaluation</h3><span>{checks.filter((c) => c.pass).length}/{checks.length} passed</span></div>
            <div className="checks">
              {checks.map((check) => (
                <div className={`check ${check.pass ? "pass" : "deny"}`} key={check.id}>
                  <span className="check-icon">{check.pass ? "✓" : "×"}</span>
                  <div><strong>{check.id}</strong><p>{check.detail}</p></div>
                </div>
              ))}
            </div>
          </article>

          <article className="panel manifest-panel">
            <div className="manifest-heading"><h3>Manifest preview</h3><button onClick={copyManifest}>{copied ? "Copied" : "Copy"}</button></div>
            <pre><code>{manifestPreview(intent)}</code></pre>
          </article>
        </div>
      </section>

      <section className="boundary">
        <div><p className="step">03 / APPROVAL BOUNDARY</p><h2>The public demo stops before apply.</h2></div>
        <p>Real deployment stays in the authenticated CLI. A language model can propose intent; only deterministic templates, policy checks, and explicit human approval can change infrastructure.</p>
      </section>

      <footer><span>Golden Path Engine</span><span>Secure-by-default local platform MVP</span></footer>
    </main>
  );
}
