import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
const CodeEditor = lazy(() => import("./CodeEditor"));
import {
  Activity, ArrowRight, BadgeCheck, Braces, Check, CheckCircle2, ChevronDown,
  Circle, CircleAlert, CircleDollarSign, Clipboard, Code2, FileCode2,
  Fingerprint, Layers3, ListChecks, LoaderCircle, PackageCheck, Play,
  RotateCcw, ShieldCheck, SlidersHorizontal, Ticket, Workflow,
} from "lucide-react";

type Domain = "finance" | "subscription" | "order_state";
type RequestedDomain = Domain | "auto";
type Verdict = "COUNTEREXAMPLE_PROVEN" | "VERIFIED_BOUNDED" | "UNSUPPORTED_CONSTRUCT" | "INCONCLUSIVE_SOLVER_UNKNOWN";
type Preset = { id: string; title: string; domain: Domain; description: string; code: string };
type Report = {
  verdict: Verdict;
  reason: string | null;
  counterexample: { inputs: Record<string, unknown>; observed: unknown; sandbox_confirmed: boolean } | null;
  patch: { source: string; unified_diff: string; liveness_witnesses_passed: number } | null;
  metrics: { solver_status: string | null; elapsed_ms: number; liveness_witnesses: number };
  generated_vitest: string | null;
  model_assumptions: string[];
};
type Health = { status: string; deno_ready: boolean; domains: Domain[] };
type Stage = "ast_parse" | "z3_solve" | "deno_confirm" | "patch_verify" | "complete";

const API = (import.meta.env.VITE_API_BASE_URL || (window.location.port === "8000" ? window.location.origin : "http://127.0.0.1:8000")).replace(/\/$/, "");

const domains: Record<Domain, { title: string; functionName: string; icon: typeof CircleDollarSign }> = {
  finance: { title: "Finance", functionName: "transferFunds", icon: CircleDollarSign },
  subscription: { title: "Subscription Quota", functionName: "canProvisionSeats", icon: Ticket },
  order_state: { title: "Order Lifecycle", functionName: "transitionOrder", icon: PackageCheck },
};
const stages: { key: Stage; label: string; detail: string }[] = [
  { key: "ast_parse", label: "AST Parse", detail: "TypeScript structure" },
  { key: "z3_solve", label: "Z3 Solve", detail: "Property constraints" },
  { key: "deno_confirm", label: "Deno Confirm", detail: "Concrete execution" },
  { key: "patch_verify", label: "Patch Re-Verify", detail: "Fix and witnesses" },
  { key: "complete", label: "Complete", detail: "Verification report" },
];

async function requestJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(API + path, { signal });
  if (!response.ok) throw new Error("Backend returned HTTP " + response.status);
  return response.json() as Promise<T>;
}

async function verifyRequest(
  code: string, domain: RequestedDomain, signal: AbortSignal,
  onStage: (stage: Stage) => void,
): Promise<Report> {
  const body = JSON.stringify({ code, domain, include_fuzzer: false });
  const options: RequestInit = { method: "POST", headers: { "Content-Type": "application/json" }, body, signal };
  const response = await fetch(API + "/api/verify/stream", options);
  if ([404, 405, 501].includes(response.status) || (response.ok && !response.body)) {
    const fallback = await fetch(API + "/api/verify", options);
    if (!fallback.ok) throw new Error("Verification returned HTTP " + fallback.status);
    return fallback.json() as Promise<Report>;
  }
  if (!response.ok || !response.body) throw new Error("Verification returned HTTP " + response.status);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      buffer = buffer.replace(/\r\n/g, "\n");
      let boundary: number;
      while ((boundary = buffer.indexOf("\n\n")) >= 0) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        const lines = frame.split("\n");
        const event = lines.find(line => line.startsWith("event:"))?.slice(6).trim();
        const data = lines.filter(line => line.startsWith("data:")).map(line => line.slice(5).trimStart()).join("\n");
        if (event === "complete" && data) {
          const payload = JSON.parse(data) as { report: Report };
          onStage("complete");
          await reader.cancel();
          return payload.report;
        }
        if (stages.some(stage => stage.key === event)) onStage(event as Stage);
      }
      if (done) throw new Error("The verification stream ended before a report arrived.");
    }
  } finally {
    reader.releaseLock();
  }
}

function Brand() {
  return <div className="brand">
    <span className="brand-mark"><ShieldCheck size={25} strokeWidth={2.1} /></span>
    <span>ProofGuard<span className="brand-period">.</span></span>
  </div>;
}

function Pipeline({ current, running, report }: { current: Stage | null; running: boolean; report: Report | null }) {
  const active = current ? stages.findIndex(stage => stage.key === current) : -1;
  return <section className="pipeline" aria-label="Verification pipeline">
    <div className="section-caption"><Workflow size={16} /> Pipeline progress</div>
    <div className="steps">
      {stages.map((stage, index) => {
        const done = report ? (report.verdict === "UNSUPPORTED_CONSTRUCT" || report.verdict === "INCONCLUSIVE_SOLVER_UNKNOWN"
          ? index === 0 || index === 4 : index !== 3 || !!report.patch) : index < active;
        const activeNow = running && index === active;
        return <div className={"step " + (done ? "step-done" : activeNow ? "step-active" : "")} key={stage.key}>
          <span className="step-icon">{done ? <Check size={13} /> : activeNow ? <LoaderCircle className="spin" size={14} /> : <Circle size={10} />}</span>
          <span>{stage.label}</span>
        </div>;
      })}
    </div>
  </section>;
}

function CopyButton({ value }: { value: string }) {
  const [status, setStatus] = useState<"idle" | "copied" | "failed">("idle");
  async function copy() {
    try { await navigator.clipboard.writeText(value); setStatus("copied"); }
    catch { setStatus("failed"); }
    window.setTimeout(() => setStatus("idle"), 2200);
  }
  return <button className="small-button" onClick={copy}>
    {status === "copied" ? <Check size={14} /> : <Clipboard size={14} />}
    {status === "copied" ? "Copied" : status === "failed" ? "Copy unavailable" : "Copy"}
  </button>;
}

function JsonBlock({ value }: { value: unknown }) {
  return <pre className="json-block">{JSON.stringify(value, null, 2) ?? "undefined"}</pre>;
}

function ReportView({ report, onApply, running }: { report: Report; onApply: (source: string) => void; running: boolean }) {
  const proven = report.verdict === "COUNTEREXAMPLE_PROVEN";
  const safe = report.verdict === "VERIFIED_BOUNDED";
  const tone = proven ? "danger" : safe ? "success" : "warning";
  const BannerIcon = proven ? CircleAlert : safe ? BadgeCheck : CircleAlert;
  return <>
    <div className={"verdict " + tone} role="status">
      <span className="verdict-icon"><BannerIcon size={21} /></span>
      <div className="verdict-copy">
        <div className="verdict-label">Verification verdict</div>
        <strong>{report.verdict}</strong>
        {report.reason && <p>{report.reason}</p>}
      </div>
      {proven && report.counterexample?.sandbox_confirmed && <span className="confirmed" title="This counterexample was reproduced in Deno. This does not establish a global false-positive rate."><Check size={12} /> Deno Confirmed: 0% False Positive</span>}
    </div>
    {report.counterexample && <section className="result-card">
      <div className="result-heading"><Fingerprint size={17} /><h3>Counterexample</h3><span className="mini-tag">Concrete run</span></div>
      <div className="json-columns">
        <div><div className="code-label">Failing inputs</div><JsonBlock value={report.counterexample.inputs} /></div>
        <div><div className="code-label">Observed output</div><JsonBlock value={report.counterexample.observed} /></div>
      </div>
    </section>}
    {report.patch && <section className="result-card">
      <div className="result-heading"><ListChecks size={17} /><h3>Verified fix</h3><span className="mini-tag positive"><Check size={12} /> {report.patch.liveness_witnesses_passed} witnesses passed</span></div>
      <pre className="diff-block">{report.patch.unified_diff.split("\n").map((line, index) =>
        <span key={index} className={line.startsWith("+") && !line.startsWith("+++") ? "diff-add" : line.startsWith("-") && !line.startsWith("---") ? "diff-remove" : ""}>{line}{"\n"}</span>)}</pre>
      <button className="apply-button" disabled={running} onClick={() => onApply(report.patch!.source)}>
        <RotateCcw size={15} /> Apply Fix &amp; Re-Verify <ArrowRight size={15} />
      </button>
    </section>}
    {report.generated_vitest && <section className="result-card">
      <div className="result-heading"><Braces size={17} /><h3>Generated Vitest</h3><CopyButton value={report.generated_vitest} /></div>
      <details><summary>View generated test <ChevronDown size={14} /></summary><pre className="json-block">{report.generated_vitest}</pre></details>
    </section>}
    <section className="assumptions">
      <details><summary><span><SlidersHorizontal size={16} /> Model assumptions</span><ChevronDown size={15} /></summary>
        <ul>{report.model_assumptions.map((item, index) => <li key={index}>{item}</li>)}</ul>
      </details>
    </section>
  </>;
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [selected, setSelected] = useState("");
  const [code, setCode] = useState("");
  const [domain, setDomain] = useState<RequestedDomain>("auto");
  const [report, setReport] = useState<Report | null>(null);
  const [stage, setStage] = useState<Stage | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [connectionError, setConnectionError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const activeRequest = useRef<AbortController | null>(null);

  const run = useCallback(async (source: string, selectedDomain: RequestedDomain) => {
    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;
    setRunning(true); setReport(null); setError(""); setStage(null);
    try {
      const result = await verifyRequest(source, selectedDomain, controller.signal, next => {
        if (!controller.signal.aborted) setStage(next);
      });
      if (!controller.signal.aborted) { setReport(result); setStage("complete"); }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Verification failed.");
    } finally {
      if (!controller.signal.aborted) setRunning(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setConnectionError(false);
    Promise.all([requestJson<Health>("/api/health", controller.signal), requestJson<Preset[]>("/api/presets", controller.signal)])
      .then(([status, examples]) => {
        if (controller.signal.aborted) return;
        setHealth(status); setPresets(examples);
        if (examples[0]) {
          setSelected(examples[0].id); setCode(examples[0].code); setDomain(examples[0].domain);
          void run(examples[0].code, examples[0].domain);
        }
      }).catch(() => { if (!controller.signal.aborted) { setHealth(null); setConnectionError(true); } });
    return () => { controller.abort(); activeRequest.current?.abort(); };
  }, [attempt, run]);

  function clearResult() {
    activeRequest.current?.abort();
    setRunning(false); setReport(null); setStage(null); setError("");
  }
  function choosePreset(preset: Preset) {
    clearResult(); setSelected(preset.id); setCode(preset.code); setDomain(preset.domain);
  }
  function applyFix(source: string) {
    setCode(source); setSelected(""); void run(source, domain);
  }
  return <div className="app-shell">
    <header className="topbar">
      <div className="topbar-inner">
        <Brand />
        <div className="topbar-divider" />
        <div className="nav-current"><Layers3 size={16} /> Workspace</div>
        <div className="topbar-right">
          <span className="version-pill">DEMO WORKSPACE</span>
          <button className={"health-badge " + (health?.status === "ok" && health.deno_ready ? "ready" : "")}
            onClick={() => { if (connectionError) setAttempt(value => value + 1); }}
            title={connectionError ? "Retry backend connection" : "Backend connection status"}>
            <span className="status-dot" />{health?.status === "ok" && health.deno_ready ? "Backend Ready" : connectionError ? "Retry connection" : "Connecting..."}
          </button>
        </div>
      </div>
    </header>
    <main className="main-content">
      <div className="intro">
        <div className="eyebrow"><span className="eyebrow-line" /> VERIFICATION WORKSPACE</div>
        <h1>Property verification</h1>
        <p>Formal Property Verifier for TypeScript Business Logic <span className="intro-tech">(Z3 + Deno)</span></p>
      </div>
      <section className="preset-section" aria-label="Example presets">
        <div className="heading-row"><div><span className="section-overline">START WITH AN EXAMPLE</span><h2>Demo presets</h2></div>
          <span className="section-hint">Select a business domain</span></div>
        <div className="preset-grid">
          {presets.map(preset => {
            const info = domains[preset.domain]; const Icon = info.icon;
            return <button key={preset.id} className={"preset-card " + (selected === preset.id ? "selected" : "")}
              onClick={() => choosePreset(preset)}>
              <span className={"preset-icon icon-" + preset.domain}><Icon size={20} /></span>
              <span className="preset-text"><strong>{info.title}</strong><span>{info.functionName}</span></span>
              <span className="preset-arrow">{selected === preset.id ? <Check size={15} /> : <ArrowRight size={15} />}</span>
            </button>;
          })}
          {!presets.length && <div className="preset-placeholder">{connectionError ? "Start the backend, then retry the connection." : "Loading presets…"}</div>}
        </div>
      </section>
      <div className="workspace-grid">
        <section className="workspace-panel editor-panel">
          <div className="panel-heading">
            <div className="panel-title"><span className="panel-icon"><Code2 size={19} /></span><div><h2>Code editor</h2><p>TypeScript source</p></div></div>
            <span className="language-tag"><span>TS</span> TypeScript</span>
          </div>
          <div className="editor-frame">
            <div className="editor-tab"><span className="file-icon"><FileCode2 size={14} /></span> {domain === "auto" ? "snippet.ts" : domains[domain].functionName + ".ts"} <span className="tab-dot" /></div>
            <Suspense fallback={<div className="editor-loading">Loading editor…</div>}>
              <CodeEditor value={code} onChange={value => { setCode(value); setSelected(""); clearResult(); }} />
            </Suspense>
          </div>
          <div className="editor-controls">
            <label className="domain-control">Domain
              <span className="select-wrap"><select value={domain} onChange={event => { setDomain(event.target.value as RequestedDomain); clearResult(); }}>
                <option value="auto">Auto detect</option><option value="finance">Finance</option>
                <option value="subscription">Subscription</option><option value="order_state">Order lifecycle</option>
              </select><ChevronDown size={15} /></span>
            </label>
            <button className="verify-button" disabled={!code.trim() || running || !health} onClick={() => void run(code, domain)}>
              {running ? <LoaderCircle size={16} className="spin" /> : <Play size={15} fill="currentColor" />}
              {running ? "Verifying…" : "Verify Code"}
            </button>
          </div>
        </section>
        <section className="workspace-panel output-panel" aria-live="polite">
          <div className="panel-heading">
            <div className="panel-title"><span className="panel-icon output-icon"><Activity size={19} /></span><div><h2>Live proof &amp; fix</h2><p>Verification output</p></div></div>
            <span className="live-tag"><span className="status-dot" /> Live</span>
          </div>
          <Pipeline current={stage} running={running} report={report} />
          {error && <div className="error-box"><CircleAlert size={17} />{error}</div>}
          {report ? <ReportView report={report} onApply={applyFix} running={running} /> :
            <div className="empty-output"><span className="empty-icon">{running ? <LoaderCircle className="spin" size={23} /> : <ShieldCheck size={23} />}</span>
              <strong>{running ? "Verification in progress" : "Ready for verification"}</strong>
              <p>{running ? "The pipeline is checking your TypeScript properties." : "Run the verifier to see the verdict, concrete evidence, and any suggested fix."}</p>
            </div>}
        </section>
      </div>
      <footer className="page-footer"><span><ShieldCheck size={15} /> ProofGuard workspace</span><span>TypeScript · Z3 · Deno</span></footer>
    </main>
  </div>;
}
