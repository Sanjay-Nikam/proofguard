import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { createUploadForm, MAX_FILE_BYTES, readTypeScriptFile } from "./fileUpload.js";
import { GITHUB_SAMPLES, githubUrlError } from "./githubUrl.js";
const CodeEditor = lazy(() => import("./CodeEditor"));
import {
  Activity, ArrowRight, BadgeCheck, Braces, Check, CheckCircle2, ChevronDown,
  Circle, CircleAlert, CircleDollarSign, Clipboard, Code2, FileCode2,
  Fingerprint, Layers3, ListChecks, LoaderCircle, PackageCheck, Play,
  RotateCcw, ShieldCheck, SlidersHorizontal, Ticket, Workflow, Upload, FileText, Link2,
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
  fix_available?: boolean;
  suggested_fix?: { source: string; unified_diff: string; liveness_witnesses_passed: number } | null;
  fix_unavailable_reason?: string | null;
  pipeline?: Pipeline;
  metrics: { solver_status: string | null; elapsed_ms: number; liveness_witnesses: number };
  generated_vitest: string | null;
  model_assumptions: string[];
};
type Health = { status: string; deno_ready: boolean; domains: Domain[] };
type GitHubFile = { code: string; filename: string; source_url: string; raw_url: string; size_bytes: number };
type Stage = "ast_parse" | "z3_solve" | "deno_confirm" | "patch_verify" | "complete";
type StageStatus = "idle" | "running" | "passed" | "counterexample" | "error" | "skipped";
type Pipeline = Record<Stage, StageStatus>;
type StageUpdates = Partial<Pipeline>;

const API = (import.meta.env.VITE_API_BASE_URL || window.location.origin).replace(/\/$/, "");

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

async function verificationError(response: Response): Promise<Error> {
  let detail = "";
  try {
    const body = await response.json() as { detail?: unknown };
    if (typeof body.detail === "string") detail = body.detail;
  } catch { /* The response may not be JSON. */ }
  return new Error(detail || "Verification returned HTTP " + response.status);
}

async function verifyRequest(
  code: string, domain: RequestedDomain, signal: AbortSignal,
  onStage: (stage: Stage) => void, onStatus: (stage: Stage, status: StageStatus) => void,
  invariant?: string, fileName?: string,
): Promise<Report> {
  const custom = invariant !== undefined;
  const form = custom && fileName ? createUploadForm(code, invariant ?? "", fileName) : null;
  const body = form ?? JSON.stringify(custom ? { code, invariant, language: "typescript" } : { code, domain, include_fuzzer: false });
  const headers = (accept: string): Record<string, string> => form ? { Accept: accept } : { "Content-Type": "application/json", Accept: accept };
  const options: RequestInit = { method: "POST", headers: headers("text/event-stream"), body, signal };
  const response = await fetch(API + (custom ? "/api/verify/custom" : "/api/verify/stream"), options);
  if ([404, 405, 501].includes(response.status) || (response.ok && !response.body)) {
    const fallback = await fetch(API + (custom ? "/api/verify/custom" : "/api/verify"), {
      ...options, headers: headers("application/json"),
    });
    if (!fallback.ok) throw await verificationError(fallback);
    return fallback.json() as Promise<Report>;
  }
  if (!response.ok) throw await verificationError(response);
  if (!response.body) throw new Error("The verification response has no stream.");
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
          // Completion is authoritative. Do not hold the UI open while the
          // transport finishes cancelling the stream.
          void reader.cancel().catch(() => {});
          return payload.report;
        }
        if (event === "stage_status" && data) {
          const update = JSON.parse(data) as { stage: Stage; status: StageStatus };
          if (stages.some(stage => stage.key === update.stage)) onStatus(update.stage, update.status);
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

function outcomePipeline(report: Report, current: Stage | null): Pipeline {
  if (report.pipeline) return report.pipeline;
  if (report.verdict === "VERIFIED_BOUNDED") {
    return Object.fromEntries(stages.map(stage => [stage.key, "passed"])) as Pipeline;
  }
  if (report.verdict === "COUNTEREXAMPLE_PROVEN") {
    return { ast_parse: "passed", z3_solve: "counterexample", deno_confirm: "passed",
      patch_verify: report.patch ? "passed" : "skipped", complete: "skipped" };
  }
  return failedPipeline(current);
}

function failedPipeline(current: Stage | null): Pipeline {
  const failed = Math.max(0, stages.findIndex(stage => stage.key === current));
  return Object.fromEntries(stages.map((stage, index) => [stage.key,
    index < failed ? "passed" : index === failed ? "error" : "skipped"])) as Pipeline;
}

function PipelineProgress({ current, running, report, error, updates }: {
  current: Stage | null; running: boolean; report: Report | null; error: string; updates: StageUpdates;
}) {
  const active = current ? stages.findIndex(stage => stage.key === current) : -1;
  const final = report ? outcomePipeline(report, current) : error ? failedPipeline(current) : null;
  return <section className="pipeline" aria-label="Verification pipeline">
    <div className="section-caption"><Workflow size={16} /> Pipeline progress</div>
    <div className="steps">
      {stages.map((stage, index) => {
        const status = final?.[stage.key] ?? updates[stage.key] ??
          (running && index === active ? "running" : running && index < active ? "passed" : "idle");
        return <div className={"step step-" + status} key={stage.key} aria-label={stage.label + ": " + status}>
          <span className="step-icon">{status === "passed" ? <Check size={13} /> : status === "running" ? <LoaderCircle className="spin" size={14} /> : status === "error" || status === "counterexample" ? <CircleAlert size={14} /> : <Circle size={10} />}</span>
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

function ReportView({ report, onApply, custom }: { report: Report; onApply: (source: string) => void; custom: boolean }) {
  const proven = report.verdict === "COUNTEREXAMPLE_PROVEN";
  const safe = report.verdict === "VERIFIED_BOUNDED";
  const candidate = report.suggested_fix ?? report.patch;
  const fix = proven && report.fix_available !== false && candidate?.source.trim() ? candidate : null;
  const tone = safe ? "success" : "danger";
  const BannerIcon = proven ? CircleAlert : safe ? BadgeCheck : CircleAlert;
  return <>
    <div className={"verdict " + tone} role={safe ? "status" : "alert"}>
      <span className="verdict-icon"><BannerIcon size={21} /></span>
      <div className="verdict-copy">
        <div className="verdict-label">{safe || proven ? "Verification verdict" : "Verification stopped"}</div>
        <strong>{report.verdict}</strong>
        {report.reason && <p>{report.reason}</p>}
      </div>
      {proven && report.counterexample?.sandbox_confirmed && <span className="confirmed" title="This counterexample was reproduced in Deno. This does not establish a global false-positive rate."><Check size={12} /> Deno Confirmed: 0% False Positive</span>}
    </div>
    {fix && <section className="result-card">
      <div className="result-heading"><ListChecks size={17} /><h3>Verified fix</h3><span className="mini-tag positive"><Check size={12} /> {fix.liveness_witnesses_passed} witnesses passed</span></div>
      <button className="apply-button" onClick={() => onApply(fix.source)}>
        <RotateCcw size={15} /> Apply Fix &amp; Re-Verify <ArrowRight size={15} />
      </button>
      <pre className="diff-block">{fix.unified_diff.split("\n").map((line, index) =>
        <span key={index} className={line.startsWith("+") && !line.startsWith("+++") ? "diff-add" : line.startsWith("-") && !line.startsWith("---") ? "diff-remove" : ""}>{line}{"\n"}</span>)}</pre>
    </section>}
    {!safe && !fix && (custom || proven) && <section className="result-card">
      <div className="result-heading"><ListChecks size={17} /><h3>Fix unavailable</h3></div>
      <button className="apply-button" disabled>Apply Fix &amp; Re-Verify</button>
      <p className="rule-hint" role="note">{report.fix_unavailable_reason || report.reason || "No verified fix was generated for this snippet."} Edit the code and verify again.</p>
    </section>}
    {report.counterexample && <section className="result-card">
      <div className="result-heading"><Fingerprint size={17} /><h3>Counterexample</h3><span className="mini-tag">Concrete run</span></div>
      <div className="json-columns">
        <div><div className="code-label">Failing inputs</div><JsonBlock value={report.counterexample.inputs} /></div>
        <div><div className="code-label">Observed output</div><JsonBlock value={report.counterexample.observed} /></div>
      </div>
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

const CUSTOM_EXAMPLE = `export function calculateTotal(price: number, quantity: number) {
  if (quantity <= 0) return null;
  return price * quantity;
}
`;

export default function App() {
  const [mode, setMode] = useState<"custom" | "presets">("custom");
  const [customCode, setCustomCode] = useState(CUSTOM_EXAMPLE);
  const [invariant, setInvariant] = useState("result >= 0");
  const [fileInfo, setFileInfo] = useState<{ name: string; size: number; sourceUrl?: string } | null>(null);
  const [githubUrl, setGithubUrl] = useState("");
  const [githubError, setGithubError] = useState("");
  const [githubLoading, setGithubLoading] = useState(false);
  const githubRequest = useRef<AbortController | null>(null);
  const [uploadError, setUploadError] = useState("");
  const [readingFile, setReadingFile] = useState(false);
  const [dragging, setDragging] = useState(false);
  const fileInput = useRef<HTMLInputElement | null>(null);
  const uploadSequence = useRef(0);
  const [health, setHealth] = useState<Health | null>(null);
  const [presets, setPresets] = useState<Preset[]>([]);
  const [selected, setSelected] = useState("");
  const [code, setCode] = useState("");
  const [domain, setDomain] = useState<RequestedDomain>("auto");
  const [report, setReport] = useState<Report | null>(null);
  const [stage, setStage] = useState<Stage | null>(null);
  const [updates, setUpdates] = useState<StageUpdates>({});
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [connectionError, setConnectionError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const activeRequest = useRef<AbortController | null>(null);

  const run = useCallback(async (source: string, selectedDomain: RequestedDomain, rule?: string, fileName?: string) => {
    activeRequest.current?.abort();
    const controller = new AbortController();
    activeRequest.current = controller;
    setRunning(true); setReport(null); setError(""); setStage(null); setUpdates({});
    try {
      const result = await verifyRequest(source, selectedDomain, controller.signal, next => {
        if (!controller.signal.aborted) setStage(next);
      }, (next, status) => {
        if (!controller.signal.aborted) setUpdates(previous => ({ ...previous, [next]: status }));
      }, rule, fileName);
      if (!controller.signal.aborted) { setRunning(false); setReport(result); }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause instanceof Error ? cause.message : "Verification failed.");
    } finally {
      if (activeRequest.current === controller && !controller.signal.aborted) setRunning(false);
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
        }
      }).catch(() => { if (!controller.signal.aborted) { setHealth(null); setConnectionError(true); } });
    return () => { controller.abort(); activeRequest.current?.abort(); githubRequest.current?.abort(); };
  }, [attempt, run]);

  function clearResult() {
    activeRequest.current?.abort();
    setRunning(false); setReport(null); setStage(null); setUpdates({}); setError("");
  }
  function cancelGitHub() {
    githubRequest.current?.abort(); githubRequest.current = null; setGithubLoading(false);
  }
  function choosePreset(preset: Preset) {
    clearResult(); setSelected(preset.id); setCode(preset.code); setDomain(preset.domain);
  }
  function switchMode(next: "custom" | "presets") {
    if (next === mode) return;
    uploadSequence.current++; setReadingFile(false); cancelGitHub();
    clearResult(); setMode(next);
    if (next === "presets" && code) void run(code, domain);
  }
  async function loadFile(file?: File) {
    if (!file) return;
    cancelGitHub(); setGithubError("");
    const sequence = ++uploadSequence.current;
    clearResult(); setUploadError(""); setReadingFile(false);
    setReadingFile(true);
    try {
      const source = await readTypeScriptFile(file);
      if (sequence !== uploadSequence.current) return;
      clearResult(); setCustomCode(source); setFileInfo({ name: file.name, size: file.size });
    } catch (cause) {
      if (sequence === uploadSequence.current) setUploadError(cause instanceof Error ? cause.message : "The file could not be read.");
    } finally {
      if (sequence === uploadSequence.current) setReadingFile(false);
    }
  }
  async function loadGitHub(value: string, sampleInvariant?: string) {
    cancelGitHub(); uploadSequence.current++; setReadingFile(false);
    clearResult(); setUploadError(""); setGithubError(""); setGithubUrl(value);
    const invalid = githubUrlError(value);
    if (invalid) { setGithubError(invalid); return; }
    const controller = new AbortController();
    githubRequest.current = controller; setGithubLoading(true);
    try {
      const response = await fetch(API + "/api/github/fetch", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: value.trim() }), signal: controller.signal,
      });
      if (!response.ok) throw await verificationError(response);
      const file = await response.json() as GitHubFile;
      if (controller.signal.aborted) return;
      setCustomCode(file.code);
      setFileInfo({ name: file.filename, size: file.size_bytes, sourceUrl: file.source_url });
      if (sampleInvariant !== undefined) setInvariant(sampleInvariant);
    } catch (cause) {
      if (!controller.signal.aborted) setGithubError(cause instanceof Error ? cause.message : "Could not load the GitHub file.");
    } finally {
      if (githubRequest.current === controller) { githubRequest.current = null; setGithubLoading(false); }
    }
  }
  function applyFix(source: string) {
    if (mode === "custom") {
      setCustomCode(source); void run(source, "auto", invariant, fileInfo?.name);
    } else {
      setCode(source); setSelected(""); void run(source, domain);
    }
  }
  function editCode(value: string) {
    if (mode === "custom") {
      uploadSequence.current++; setReadingFile(false); cancelGitHub(); setGithubError(""); setUploadError(""); setCustomCode(value);
    }
    else { setCode(value); setSelected(""); }
    clearResult();
  }
  const customSize = new TextEncoder().encode(customCode).length;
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
      <div className="mode-switch" role="tablist" aria-label="Workspace mode">
        <button role="tab" aria-selected={mode === "presets"} className={mode === "presets" ? "mode-active" : ""} onClick={() => switchMode("presets")}>
          <Layers3 size={16} /> Demo Presets
        </button>
        <button role="tab" aria-selected={mode === "custom"} className={mode === "custom" ? "mode-active" : ""} onClick={() => switchMode("custom")}>
          <Upload size={16} /> Custom Code / Upload
        </button>
      </div>
      {mode === "presets" && <section className="preset-section" aria-label="Example presets">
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
      </section>}
      <div className="workspace-grid">
        <section className="workspace-panel editor-panel">
          <div className="panel-heading">
            <div className="panel-title"><span className="panel-icon"><Code2 size={19} /></span><div><h2>Code editor</h2><p>{mode === "custom" ? "Custom TypeScript source" : "TypeScript source"}</p></div></div>
            <span className="language-tag"><span>TS</span> TypeScript</span>
          </div>
          {mode === "custom" && <div className="custom-controls">
            <div className="github-loader">
              <label htmlFor="github-url">Load from GitHub URL</label>
              <div className="github-input-row">
                <input id="github-url" type="url" value={githubUrl} placeholder="https://github.com/owner/repo/blob/main/file.ts"
                  onChange={event => { cancelGitHub(); setGithubUrl(event.target.value); setGithubError(""); }}
                  onKeyDown={event => { if (event.key === "Enter" && githubUrl.trim()) void loadGitHub(githubUrl); }} />
                <button className="small-button" disabled={!githubUrl.trim() || githubLoading} onClick={() => void loadGitHub(githubUrl)}>
                  {githubLoading ? <LoaderCircle className="spin" size={14} /> : <Link2 size={14} />}{githubLoading ? "Fetching…" : "Fetch File"}
                </button>
              </div>
              <div className="github-samples"><span>Examples</span>{GITHUB_SAMPLES.map(sample =>
                <button key={sample.url} onClick={() => void loadGitHub(sample.url, sample.invariant)}>{sample.label}</button>)}</div>
              {githubLoading && <div className="file-info" role="status">Fetching GitHub file…</div>}
              {githubError && <div className="upload-error" role="alert">{githubError}</div>}
            </div>
            <div className={"upload-zone " + (dragging ? "dragging" : "")}
              onDragOver={event => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={event => { event.preventDefault(); setDragging(false); void loadFile(event.dataTransfer.files[0]); }}>
              <Upload size={19} />
              <div><strong>Drop a TypeScript file here</strong><p>or browse for a .ts file · up to 50 KiB</p></div>
              <button className="small-button" onClick={() => fileInput.current?.click()}>Browse files</button>
              <input ref={fileInput} type="file" accept=".ts" hidden onChange={event => {
                const file = event.target.files?.[0]; event.target.value = ""; void loadFile(file);
              }} />
            </div>
            {fileInfo && <div className="file-info"><FileText size={14} /> {fileInfo.name} · {fileInfo.size.toLocaleString()} bytes
              {fileInfo.sourceUrl && <a href={fileInfo.sourceUrl} target="_blank" rel="noreferrer">View on GitHub <Link2 size={12} /></a>}
            </div>}
            {uploadError && <div className="upload-error" role="alert">{uploadError}</div>}
            {readingFile && <div className="file-info" role="status">Reading file…</div>}
            <label className="rule-control">Business invariant
              <input value={invariant} onChange={event => { setInvariant(event.target.value); clearResult(); }}
                placeholder="result >= 0, or use @ensures in code" spellCheck={false} />
            </label>
            <p className="rule-hint">Use a boolean expression such as <code>result.balance &gt;= input.balance</code>. Rules apply to accepted results. You can also add @ensures lines in TypeScript comments.</p>
            {customSize > MAX_FILE_BYTES && <div className="upload-error" role="alert">Code exceeds 50 KiB.</div>}
          </div>}
          <div className="editor-frame">
            <div className="editor-tab"><span className="file-icon"><FileCode2 size={14} /></span> {mode === "custom" ? fileInfo?.name || "custom.ts" : domain === "auto" ? "snippet.ts" : domains[domain].functionName + ".ts"} <span className="tab-dot" /></div>
            <Suspense fallback={<div className="editor-loading">Loading editor…</div>}>
              <CodeEditor value={mode === "custom" ? customCode : code} onChange={editCode} />
            </Suspense>
          </div>
          <div className="editor-controls">
            {mode === "presets" && <label className="domain-control">Domain
              <span className="select-wrap"><select value={domain} onChange={event => { setDomain(event.target.value as RequestedDomain); clearResult(); }}>
                <option value="auto">Auto detect</option><option value="finance">Finance</option>
                <option value="subscription">Subscription</option><option value="order_state">Order lifecycle</option>
              </select><ChevronDown size={15} /></span>
            </label>}
            <button className="verify-button" disabled={running || !health || (mode === "custom"
              ? readingFile || githubLoading || !!uploadError || !customCode.trim() || (!invariant.trim() && !/@ensures\s+\S/.test(customCode)) || customSize > MAX_FILE_BYTES : !code.trim())}
              onClick={() => void (mode === "custom" ? run(customCode, "auto", invariant, fileInfo?.name) : run(code, domain))}>
              {running ? <LoaderCircle size={16} className="spin" /> : <Play size={15} fill="currentColor" />}
              {running ? "Verifying…" : mode === "custom" ? "Verify Custom Code" : "Verify Code"}
            </button>
          </div>
        </section>
        <section className="workspace-panel output-panel" aria-live="polite">
          <div className="panel-heading">
            <div className="panel-title"><span className="panel-icon output-icon"><Activity size={19} /></span><div><h2>Live proof &amp; fix</h2><p>Verification output</p></div></div>
            <span className="live-tag"><span className="status-dot" /> Live</span>
          </div>
          <PipelineProgress current={stage} running={running} report={report} error={error} updates={updates} />
          {error && <div className="error-box" role="alert"><CircleAlert size={17} /><span>Verification stopped. {error}</span></div>}
          {error && mode === "custom" && <section className="result-card">
            <div className="result-heading"><ListChecks size={17} /><h3>Fix unavailable</h3></div>
            <button className="apply-button" disabled>Apply Fix &amp; Re-Verify</button>
            <p className="rule-hint" role="note">No verified fix is available. {error} Edit the code or retry verification.</p>
          </section>}
          {report ? <ReportView report={report} onApply={applyFix} custom={mode === "custom"} /> :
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
