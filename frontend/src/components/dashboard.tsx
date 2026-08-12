"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";

import type { ActionType, Credential, Execution, ExecutionDetail, Workflow } from "@/lib/types";

type Section = "overview" | "workflows" | "executions" | "credentials" | "settings";

interface WorkflowDraft {
  name: string;
  actionType: ActionType;
  message: string;
  url: string;
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  credentialId: string;
  webhookSecret: string;
}

const EMPTY_DRAFT: WorkflowDraft = {
  name: "",
  actionType: "log",
  message: "Order received",
  url: "https://example.com/webhooks/orders",
  method: "POST",
  credentialId: "",
  webhookSecret: "",
};

const navItems: Array<{ id: Section; label: string; icon: string }> = [
  { id: "overview", label: "Overview", icon: "grid" },
  { id: "workflows", label: "Workflows", icon: "flow" },
  { id: "executions", label: "Executions", icon: "pulse" },
  { id: "credentials", label: "Credentials", icon: "key" },
  { id: "settings", label: "Settings", icon: "settings" },
];

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const paths: Record<string, React.ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></>,
    flow: <><circle cx="6" cy="6" r="3"/><circle cx="18" cy="18" r="3"/><path d="M9 6h3a6 6 0 0 1 6 6v3M6 9v9h9"/></>,
    pulse: <path d="M3 12h4l2.5-7 5 14 2.5-7h4"/>,
    key: <><circle cx="8" cy="15" r="4"/><path d="m11 12 9-9m-3 3 3 3m-6 0 3 3"/></>,
    settings: <><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6v.2h-4V21a1.7 1.7 0 0 0-1-1.6 1.7 1.7 0 0 0-1.9.3l-.1.1L4.2 17l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 3 14H2.8v-4H3a1.7 1.7 0 0 0 1.6-1 1.7 1.7 0 0 0-.3-1.9L4.2 7 7 4.2l.1.1a1.7 1.7 0 0 0 1.9.3A1.7 1.7 0 0 0 10 3V2.8h4V3a1.7 1.7 0 0 0 1 1.6 1.7 1.7 0 0 0 1.9-.3l.1-.1L19.8 7l-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1h.2v4H21a1.7 1.7 0 0 0-1.6 1Z"/></>,
    plus: <path d="M12 5v14M5 12h14"/>,
    arrow: <><path d="M5 12h14"/><path d="m14 7 5 5-5 5"/></>,
    copy: <><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 9V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h3"/></>,
    logout: <><path d="M10 17l5-5-5-5M15 12H3"/><path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5"/></>,
    trash: <><path d="M3 6h18M8 6V4h8v2M19 6l-1 15H6L5 6M10 11v5M14 11v5"/></>,
    edit: <><path d="m4 16-1 5 5-1L19 9l-4-4L4 16Z"/><path d="m13 7 4 4"/></>,
    refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M6.1 9a7 7 0 0 1 11.5-2L20 12M4 12l2.4 5a7 7 0 0 0 11.5-2"/></>,
  };
  return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">{paths[name]}</svg>;
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api/relayrun/${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const data = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

function formatDate(value: string | null) {
  if (!value) return "—";
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}

function Status({ value }: { value: string }) {
  return <span className={`status status-${value}`}><span />{value.replace("_", " ")}</span>;
}

function Login({ onConnected }: { onConnected: () => void }) {
  const [apiKey, setApiKey] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function connect(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    const response = await fetch("/api/session", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ apiKey }),
    });
    setLoading(false);
    if (!response.ok) {
      setError("That key could not authenticate with RelayRun.");
      return;
    }
    setApiKey("");
    onConnected();
  }

  return <main className="login-page">
    <div className="login-glow login-glow-one"/><div className="login-glow login-glow-two"/>
    <section className="login-hero">
      <div className="brand"><span className="brand-mark">R</span><span>RelayRun</span></div>
      <p className="eyebrow">EVENTS IN. OUTCOMES OUT.</p>
      <h1>Automation infrastructure,<br/><em>without the mystery.</em></h1>
      <p className="hero-copy">Receive webhooks, execute actions reliably, and understand every failure from one focused control room.</p>
      <div className="signal-strip"><span><b>01</b> Durable intake</span><span><b>02</b> Reliable workers</span><span><b>03</b> Visible history</span></div>
    </section>
    <section className="login-card-wrap">
      <form className="login-card" onSubmit={connect}>
        <div className="login-card-top"><span className="live-dot"/> Secure console</div>
        <h2>Connect to RelayRun</h2>
        <p>Your key is encrypted into an HttpOnly session cookie. It never enters browser storage or the client bundle.</p>
        <label htmlFor="api-key">
          Management API key
          <input id="api-key" type="password" autoComplete="off" required minLength={16} maxLength={256} value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder="Paste your Render bootstrap key"/>
        </label>
        {error && <div className="form-error" role="alert">{error}</div>}
        <button className="primary-button login-button" disabled={loading}>{loading ? "Verifying…" : "Open control room"}<Icon name="arrow"/></button>
        <small>Server-side verification · 8-hour session · SameSite strict</small>
      </form>
    </section>
  </main>;
}

export default function Dashboard({ initiallyConnected }: { initiallyConnected: boolean }) {
  const [connected, setConnected] = useState(initiallyConnected);
  const [section, setSection] = useState<Section>("overview");
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [credentials, setCredentials] = useState<Credential[]>([]);
  const [webhookBase, setWebhookBase] = useState("");
  const [loading, setLoading] = useState(initiallyConnected);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [showWorkflowForm, setShowWorkflowForm] = useState(false);
  const [editing, setEditing] = useState<Workflow | null>(null);
  const [draft, setDraft] = useState<WorkflowDraft>(EMPTY_DRAFT);
  const [credentialName, setCredentialName] = useState("");
  const [credentialValue, setCredentialValue] = useState("");
  const [newApiKey, setNewApiKey] = useState("");
  const [executionDetail, setExecutionDetail] = useState<ExecutionDetail | null>(null);

  const load = useCallback(async () => {
    if (!connected) return;
    setLoading(true); setError("");
    try {
      const [workflowData, executionData, credentialData, sessionResponse] = await Promise.all([
        api<Workflow[]>("workflows"), api<Execution[]>("executions"), api<Credential[]>("credentials"), fetch("/api/session").then((response) => response.json() as Promise<{ webhookBaseUrl: string | null }>),
      ]);
      setWorkflows(workflowData); setExecutions(executionData); setCredentials(credentialData); setWebhookBase(sessionResponse.webhookBaseUrl ?? "");
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load RelayRun");
    } finally { setLoading(false); }
  }, [connected]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);
  useEffect(() => { if (!notice) return; const timer = window.setTimeout(() => setNotice(""), 3000); return () => window.clearTimeout(timer); }, [notice]);

  const succeeded = executions.filter((item) => item.status === "succeeded").length;
  const failed = executions.filter((item) => ["failed", "dead_letter"].includes(item.status)).length;
  const successRate = executions.length ? Math.round((succeeded / executions.length) * 100) : 100;
  const workflowNames = useMemo(() => new Map(workflows.map((workflow) => [workflow.id, workflow.name])), [workflows]);

  if (!connected) return <Login onConnected={() => setConnected(true)}/>;

  function openCreate() { setEditing(null); setDraft(EMPTY_DRAFT); setShowWorkflowForm(true); }
  function openEdit(workflow: Workflow) {
    const step = workflow.steps[0]; const config = step?.config ?? {};
    setEditing(workflow);
    setDraft({ name: workflow.name, actionType: step?.action_type ?? "log", message: String(config.message ?? ""), url: String(config.url ?? "https://example.com/webhooks/orders"), method: (String(config.method ?? "POST") as WorkflowDraft["method"]), credentialId: String(config.credential_id ?? ""), webhookSecret: "" });
    setShowWorkflowForm(true);
  }

  async function saveWorkflow(event: FormEvent) {
    event.preventDefault(); setError("");
    const step = draft.actionType === "log"
      ? { action_type: "log", config: { message: draft.message } }
      : { action_type: "http_request", config: { url: draft.url, method: draft.method, timeout_seconds: 10, ...(draft.credentialId ? { credential_id: draft.credentialId } : {}) } };
    const payload: Record<string, unknown> = { name: draft.name, steps: [step] };
    if (draft.webhookSecret) payload.webhook_secret = draft.webhookSecret;
    if (editing) payload.version = editing.version;
    try {
      await api(editing ? `workflows/${editing.id}` : "workflows", { method: editing ? "PUT" : "POST", body: JSON.stringify(payload) });
      setShowWorkflowForm(false); setNotice(editing ? "Workflow updated" : "Workflow created"); await load();
    } catch (saveError) { setError(saveError instanceof Error ? saveError.message : "Unable to save workflow"); }
  }

  async function toggleWorkflow(workflow: Workflow) {
    try {
      await api(`workflows/${workflow.id}`, { method: "PUT", body: JSON.stringify({ is_active: !workflow.is_active, version: workflow.version }) });
      setNotice(workflow.is_active ? "Workflow paused" : "Workflow activated"); await load();
    } catch (toggleError) { setError(toggleError instanceof Error ? toggleError.message : "Unable to update workflow"); }
  }

  async function deleteWorkflow(workflow: Workflow) {
    if (!window.confirm(`Delete “${workflow.name}” and its configuration?`)) return;
    try { await api(`workflows/${workflow.id}`, { method: "DELETE" }); setNotice("Workflow deleted"); await load(); }
    catch (deleteError) { setError(deleteError instanceof Error ? deleteError.message : "Unable to delete workflow"); }
  }

  async function addCredential(event: FormEvent) {
    event.preventDefault();
    try {
      await api("credentials", { method: "POST", body: JSON.stringify({ name: credentialName, value: credentialValue }) });
      setCredentialName(""); setCredentialValue(""); setNotice("Credential encrypted and stored"); await load();
    } catch (credentialError) { setError(credentialError instanceof Error ? credentialError.message : "Unable to store credential"); }
  }

  async function createApiKey(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget); const name = String(form.get("name") ?? "");
    try {
      const created = await api<{ key: string }>("api-keys", { method: "POST", body: JSON.stringify({ name }) });
      setNewApiKey(created.key); event.currentTarget.reset();
    } catch (keyError) { setError(keyError instanceof Error ? keyError.message : "Unable to create API key"); }
  }

  async function inspectExecution(execution: Execution) {
    try {
      setExecutionDetail(await api<ExecutionDetail>(`executions/${execution.id}`));
    } catch (detailError) {
      setError(detailError instanceof Error ? detailError.message : "Unable to load execution detail");
    }
  }

  async function logout() { await fetch("/api/session", { method: "DELETE" }); setConnected(false); setWorkflows([]); setExecutions([]); }
  async function copy(value: string) { await navigator.clipboard.writeText(value); setNotice("Copied to clipboard"); }

  return <div className="app-shell">
    <aside className="sidebar">
      <button type="button" className="brand sidebar-brand" aria-label="Go to overview" onClick={() => setSection("overview")}><span className="brand-mark">R</span><span>RelayRun</span></button>
      <nav>{navItems.map((item) => <button key={item.id} className={section === item.id ? "active" : ""} onClick={() => setSection(item.id)}><Icon name={item.icon}/><span>{item.label}</span>{item.id === "executions" && failed > 0 && <b>{failed}</b>}</button>)}</nav>
      <div className="sidebar-foot"><div className="service-state"><span className="live-dot"/><div><strong>System connected</strong><small>Render API + worker</small></div></div><button className="logout-button" onClick={() => void logout()}><Icon name="logout"/>Disconnect</button></div>
    </aside>
    <main className="main-panel">
      <header className="topbar"><div><p className="eyebrow">CONTROL ROOM / {section.toUpperCase()}</p><h1>{navItems.find((item) => item.id === section)?.label}</h1></div><div className="topbar-actions"><button className="icon-button" aria-label="Refresh data" onClick={() => void load()}><Icon name="refresh"/></button><button className="primary-button" onClick={openCreate}><Icon name="plus"/>New workflow</button></div></header>
      {error && <div className="alert" role="alert"><span>!</span>{error}<button onClick={() => setError("")}>×</button></div>}
      {notice && <div className="toast">✓ {notice}</div>}
      {loading ? <div className="loading-grid"><div/><div/><div/></div> : <>
        {section === "overview" && <section className="section-stack">
          <div className="metric-grid">
            <article className="metric-card accent-card"><div className="metric-label">Active workflows<span>Live</span></div><strong>{workflows.filter((item) => item.is_active).length.toString().padStart(2, "0")}</strong><p>of {workflows.length} configured</p><div className="mini-bars">{[35,55,40,72,64,88,70,92].map((height,index)=><i key={index} style={{height:`${height}%`}}/>)}</div></article>
            <article className="metric-card"><div className="metric-label">Executions tracked</div><strong>{executions.length}</strong><p>latest 100 retained in view</p><div className="metric-icon"><Icon name="pulse" size={24}/></div></article>
            <article className="metric-card"><div className="metric-label">Success rate</div><strong>{successRate}<sup>%</sup></strong><p>{failed ? `${failed} need attention` : "All systems nominal"}</p><div className="ring" style={{"--progress": `${successRate * 3.6}deg`} as React.CSSProperties}><span/></div></article>
          </div>
          <div className="content-grid"><article className="panel"><div className="panel-head"><div><p className="eyebrow">RECENT SIGNAL</p><h2>Execution stream</h2></div><button className="text-button" onClick={() => setSection("executions")}>View all <Icon name="arrow"/></button></div><ExecutionTable executions={executions.slice(0,6)} names={workflowNames} onSelect={inspectExecution}/></article><article className="panel side-panel"><div className="panel-head"><div><p className="eyebrow">WORKFLOW HEALTH</p><h2>Ready to receive</h2></div></div><div className="health-score"><div className="health-score-content"><span>{workflows.filter((item)=>item.is_active).length}</span><p>Active endpoints</p></div></div><div className="health-list"><div><span className="health-dot good"/>API intake<b>Operational</b></div><div><span className="health-dot good"/>Worker queue<b>Connected</b></div><div><span className="health-dot warm"/>Free hosting<b>Cold starts</b></div></div></article></div>
        </section>}
        {section === "workflows" && <section className="section-stack"><div className="section-intro"><div><h2>Webhook workflows</h2><p>Each workflow owns a unique endpoint and an ordered action plan.</p></div></div>{workflows.length ? <div className="workflow-grid">{workflows.map((workflow) => <article className="workflow-card" key={workflow.id}><div className="workflow-top"><Status value={workflow.is_active ? "active" : "paused"}/><span>v{workflow.version}</span></div><div className="workflow-symbol"><Icon name="flow" size={26}/></div><h3>{workflow.name}</h3><p>{workflow.steps[0]?.action_type === "http_request" ? "HTTP request action" : "Log message action"} · {workflow.steps.length} step{workflow.steps.length === 1 ? "" : "s"}</p><div className="webhook-row"><code>{webhookBase}/hooks/{workflow.webhook_token}</code><button aria-label="Copy webhook URL" onClick={() => void copy(`${webhookBase}/hooks/${workflow.webhook_token}`)}><Icon name="copy"/></button></div><div className="workflow-actions"><button onClick={() => openEdit(workflow)}><Icon name="edit"/>Edit</button><button onClick={() => void toggleWorkflow(workflow)}>{workflow.is_active ? "Pause" : "Activate"}</button><button className="danger" aria-label="Delete workflow" onClick={() => void deleteWorkflow(workflow)}><Icon name="trash"/></button></div></article>)}</div> : <EmptyState title="No workflows yet" copy="Create your first webhook workflow and RelayRun will give it a unique endpoint." action={openCreate}/>}</section>}
        {section === "executions" && <section className="panel full-panel"><div className="panel-head"><div><p className="eyebrow">AT-LEAST-ONCE DELIVERY</p><h2>Execution history</h2><p>Newest 100 executions. Select a row to inspect attempts and output.</p></div><button className="icon-button" onClick={() => void load()}><Icon name="refresh"/></button></div><ExecutionTable executions={executions} names={workflowNames} onSelect={inspectExecution}/></section>}
        {section === "credentials" && <section className="credentials-layout"><article className="panel"><div className="panel-head"><div><p className="eyebrow">ENCRYPTED AT REST</p><h2>Integration credentials</h2><p>Values are write-only and decrypted only in worker memory.</p></div></div><div className="credential-list">{credentials.map((credential) => <div key={credential.id}><span className="credential-icon"><Icon name="key"/></span><div><strong>{credential.name}</strong><small>Added {formatDate(credential.created_at)}</small></div><code>••••••••••••</code></div>)}{!credentials.length && <p className="muted">No credentials stored.</p>}</div></article><form className="panel compact-form" onSubmit={addCredential}><p className="eyebrow">ADD SECRET</p><h2>Store a credential</h2><label>Name<input required maxLength={100} value={credentialName} onChange={(event)=>setCredentialName(event.target.value)} placeholder="Stripe production key"/></label><label>Secret value<input required type="password" maxLength={10000} value={credentialValue} onChange={(event)=>setCredentialValue(event.target.value)} placeholder="Value is never returned"/></label><button className="primary-button"><Icon name="key"/>Encrypt and store</button></form></section>}
        {section === "settings" && <section className="settings-grid"><article className="panel compact-form"><p className="eyebrow">ACCESS</p><h2>Create an API key</h2><p>Use separate keys for scripts and revoke them when no longer needed.</p><form onSubmit={createApiKey}><label>Key name<input name="name" required maxLength={100} placeholder="Local CLI"/></label><button className="primary-button">Generate key</button></form>{newApiKey && <div className="one-time-key"><strong>Copy now — shown once</strong><code>{newApiKey}</code><button onClick={() => void copy(newApiKey)}><Icon name="copy"/>Copy key</button></div>}</article><article className="panel security-panel"><p className="eyebrow">SESSION SECURITY</p><h2>Server-side by design</h2><ul><li><span>✓</span>API key encrypted with AES-256-GCM</li><li><span>✓</span>HttpOnly, Secure, SameSite cookie</li><li><span>✓</span>Strict proxy route allowlist</li><li><span>✓</span>Mutation origin checks</li><li><span>✓</span>No secrets in client JavaScript</li></ul><button className="secondary-button" onClick={() => void logout()}><Icon name="logout"/>End this session</button></article></section>}
      </>}
    </main>
    {showWorkflowForm && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setShowWorkflowForm(false); }}><form className="modal" onSubmit={saveWorkflow}><div className="modal-head"><div><p className="eyebrow">{editing ? "UPDATE AUTOMATION" : "NEW AUTOMATION"}</p><h2>{editing ? "Edit workflow" : "Create workflow"}</h2></div><button type="button" aria-label="Close" onClick={()=>setShowWorkflowForm(false)}>×</button></div><label>Workflow name<input required minLength={1} maxLength={200} value={draft.name} onChange={(event)=>setDraft({...draft,name:event.target.value})} placeholder="Order received"/></label><div className="field-group"><span>Action type</span><div className="segmented"><button type="button" className={draft.actionType === "log" ? "selected" : ""} onClick={()=>setDraft({...draft,actionType:"log"})}>Log message</button><button type="button" className={draft.actionType === "http_request" ? "selected" : ""} onClick={()=>setDraft({...draft,actionType:"http_request"})}>HTTP request</button></div></div>{draft.actionType === "log" ? <label>Message<input required value={draft.message} onChange={(event)=>setDraft({...draft,message:event.target.value})}/></label> : <><label>Public HTTPS URL<input required type="url" value={draft.url} onChange={(event)=>setDraft({...draft,url:event.target.value})}/></label><label>Method<select value={draft.method} onChange={(event)=>setDraft({...draft,method:event.target.value as WorkflowDraft["method"]})}>{["GET","POST","PUT","PATCH","DELETE"].map((method)=><option key={method}>{method}</option>)}</select></label><label>Credential <small>optional, injected by the worker</small><select value={draft.credentialId} onChange={(event)=>setDraft({...draft,credentialId:event.target.value})}><option value="">No credential</option>{credentials.map((credential)=><option key={credential.id} value={credential.id}>{credential.name}</option>)}</select></label></>}<label>Webhook signing secret <small>optional, 16+ characters</small><input type="password" minLength={16} maxLength={200} value={draft.webhookSecret} onChange={(event)=>setDraft({...draft,webhookSecret:event.target.value})} placeholder={editing ? "Leave blank to keep current secret" : "Protect incoming webhooks"}/></label><div className="modal-actions"><button type="button" className="secondary-button" onClick={()=>setShowWorkflowForm(false)}>Cancel</button><button className="primary-button">{editing ? "Save changes" : "Create workflow"}<Icon name="arrow"/></button></div></form></div>}
    {executionDetail && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setExecutionDetail(null); }}><section className="modal execution-modal"><div className="modal-head"><div><p className="eyebrow">EXECUTION DETAIL</p><h2>{workflowNames.get(executionDetail.workflow_id) ?? "Workflow execution"}</h2></div><button type="button" aria-label="Close" onClick={()=>setExecutionDetail(null)}>×</button></div><div className="execution-summary"><Status value={executionDetail.status}/><code>{executionDetail.id}</code><span>{formatDate(executionDetail.created_at)}</span></div>{executionDetail.error && <div className="execution-error">{executionDetail.error}</div>}<div className="step-list">{executionDetail.steps.length ? executionDetail.steps.map((step,index)=><article key={step.id}><div><span className="step-number">{index+1}</span><strong>Step {index+1}</strong><Status value={step.status}/></div><p>{step.attempts} attempt{step.attempts === 1 ? "" : "s"}</p>{step.error && <pre>{step.error}</pre>}{step.output && <pre>{JSON.stringify(step.output,null,2)}</pre>}</article>) : <div className="table-empty">The worker has not created a step attempt yet.</div>}</div></section></div>}
  </div>;
}

function ExecutionTable({ executions, names, onSelect }: { executions: Execution[]; names: Map<string,string>; onSelect?: (execution: Execution) => void }) {
  if (!executions.length) return <div className="table-empty">No executions received yet.</div>;
  return <div className="table-wrap"><table><thead><tr><th>Workflow</th><th>Status</th><th>Started</th><th>Duration</th><th>Execution ID</th></tr></thead><tbody>{executions.map((execution) => { const start = execution.started_at ? new Date(execution.started_at).getTime() : null; const finish = execution.finished_at ? new Date(execution.finished_at).getTime() : null; return <tr key={execution.id} className={onSelect ? "selectable-row" : ""} tabIndex={onSelect ? 0 : undefined} onClick={() => onSelect?.(execution)} onKeyDown={(event) => { if (event.key === "Enter") onSelect?.(execution); }}><td><strong>{names.get(execution.workflow_id) ?? "Deleted workflow"}</strong>{execution.error && <small title={execution.error}>{execution.error}</small>}</td><td><Status value={execution.status}/></td><td>{formatDate(execution.started_at ?? execution.created_at)}</td><td>{start && finish ? `${Math.max(1,finish-start)} ms` : "—"}</td><td><code>{execution.id.slice(0,8)}</code></td></tr>; })}</tbody></table></div>;
}

function EmptyState({ title, copy, action }: { title: string; copy: string; action: () => void }) {
  return <div className="empty-state"><div className="empty-symbol"><Icon name="flow" size={34}/></div><h2>{title}</h2><p>{copy}</p><button className="primary-button" onClick={action}><Icon name="plus"/>Create workflow</button></div>;
}
