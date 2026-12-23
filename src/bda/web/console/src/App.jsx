import { useCallback, useEffect, useMemo, useState } from "react";
import { api, money, when } from "./api.js";

const STATUS = { received: "Received", running: "Agents working", decided: "Decided", failed: "Needs a person" };
const ROUTE = {
  auto_credit: "Credited", approval: "Waiting for approval", no_credit: "No credit",
  already_credited: "Already credited", blocked: "Blocked by checks",
};
const DECISION = { valid: "Customer is right", partly_valid: "Customer is partly right", invalid: "Bill is correct" };
const REASON = { above_approval_limit: "Above your approval limit", outside_refund_window: "Outside the refund window" };
const EVENT = {
  "dispute.filed": "Dispute filed", "agents.started": "Agents started", "agents.finished": "Agents finished",
  "dispute.decided": "Decision recorded", "dispute.failed": "Could not resolve automatically",
  "approval.requested": "Approval requested", "approval.decided": "Approval decided", "credit.issued": "Credit issued in Stripe", "customer.followup": "Follow-up sent to the customer",
  "helpdesk.ticket_created": "Helpdesk ticket created", "helpdesk.updated": "Helpdesk ticket updated",
  "slack.approval_posted": "Approval card posted in Slack", "slack.card_updated": "Slack card updated",
  "webhooks.sent": "Webhooks delivered", "alert.repeated_error": "Repeated error alert",
  "helpdesk.error": "Helpdesk update failed", "slack.error": "Slack update failed", "webhooks.error": "Webhook delivery failed",
};
const CHANNEL = { rest: "API", console: "Console", widget: "In-app widget", email: "Email", slack: "Slack" };

function tone(row) {
  if (row.status === "failed" || row.route === "blocked") return "bad";
  if (row.route === "approval" && row.decision_status === "awaiting_approval") return "wait";
  if (row.status === "received" || row.status === "running") return "busy";
  return "done";
}

function rowLabel(row) {
  if (row.status !== "decided") return STATUS[row.status] || row.status;
  if (row.route === "approval" && row.decision_status === "approved") return "Approved";
  if (row.route === "approval" && row.decision_status === "credit_rejected") return "Rejected";
  if (row.route === "approval" && row.decision_status === "credited") return "Approved";
  return ROUTE[row.route] || "Decided";
}

// ------------------------------------------------------------------ sign in
function Login({ onIn }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try { await api.login(email, password); onIn(await api.session()); }
    catch (x) { setErr(x.status === 401 ? "That email and password don't match a desk account." : x.message); }
    finally { setBusy(false); }
  }
  return (
    <main className="login">
      <form onSubmit={submit} className="login-form">
        <h1>Dispute desk</h1>
        <p className="muted">Sign in with your company's desk account.</p>
        <label>Email<input type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>Password<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></label>
        {err && <p className="error" role="alert">{err}</p>}
        <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </main>
  );
}

// ------------------------------------------------------------------ the stub
function Stub({ res, decision }) {
  const credit = decision?.credit_minor ?? res?.credit_minor;
  return (
    <section className="stub" aria-label="Amounts">
      <div><span>Billed</span><strong className="fig">{money(res?.billed_minor)}</strong></div>
      <div><span>Should have been</span><strong className="fig">{money(res?.correct_minor)}</strong></div>
      <div className="credit"><span>Credit</span><strong className="fig">{money(credit)}</strong></div>
    </section>
  );
}

function Approve({ approval, onDone }) {
  const [busy, setBusy] = useState(null);
  const [err, setErr] = useState("");
  async function go(approve) {
    setBusy(approve ? "a" : "r"); setErr("");
    try {
      await api.decide(approval.approval_id, { approve, expected_amount_minor: approval.credit_minor,
        expected_decision_hash: approval.decision_hash });
      onDone();
    } catch (x) { setErr(x.message); }
    finally { setBusy(null); }
  }
  return (
    <div className="approve">
      <p><strong>{money(approval.credit_minor)}</strong> needs a person's approval. {REASON[approval.reason] || approval.reason}.</p>
      <div className="row">
        <button className="primary" onClick={() => go(true)} disabled={!!busy}>{busy === "a" ? "Issuing…" : `Approve ${money(approval.credit_minor)}`}</button>
        <button className="quiet" onClick={() => go(false)} disabled={!!busy}>{busy === "r" ? "Rejecting…" : "Reject"}</button>
      </div>
      {err && <p className="error" role="alert">{err}</p>}
    </div>
  );
}

function Detail({ id, me, onChanged }) {
  const [d, setD] = useState(null);
  const [err, setErr] = useState("");
  const load = useCallback(() => api.dispute(id).then(setD).catch((x) => setErr(x.message)), [id]);
  useEffect(() => { setD(null); setErr(""); load(); }, [load]);
  const busy = d && d.dispute && ["received", "running"].includes(d.dispute.status);
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(load, 3000);
    return () => clearInterval(t);
  }, [busy, load]);

  if (err) return <section className="detail"><p className="error">{err}</p></section>;
  if (!d) return <section className="detail"><p className="muted">Loading…</p></section>;
  const { dispute: ds, decision, result, events = [], links = [], approval } = d;
  const res = result?.resolution;
  const ticket = links.find((l) => l.system === "freshdesk");
  return (
    <section className="detail">
      <header className="detail-head">
        <div>
          <h2>{ds?.subject || "Billing dispute"}</h2>
          <p className="muted meta"><span>{ds?.dispute_id}</span><span>via {CHANNEL[ds?.channel] || ds?.channel}</span><span>invoice {ds?.invoice_id}</span><span>customer {ds?.customer_id}</span></p>
        </div>
        {(() => {
          const r = { status: ds?.status || "decided", route: decision?.route, decision_status: decision?.status };
          return <span className={`pill ${tone(r)}`}>{rowLabel(r)}</span>;
        })()}
      </header>

      {busy && <p className="working">The agents are collecting evidence and recalculating the invoice. This usually takes two to three minutes.</p>}

      {decision && <>
        <Stub res={res} decision={decision} />
        <dl className="facts">
          <div><dt>Decision</dt><dd>{DECISION[decision.decision] || decision.decision}</dd></div>
          <div><dt>Cause</dt><dd>{decision.root_cause === "none" ? "No billing error" : `${decision.root_cause.replaceAll("_", " ")} (${(decision.subtype || "").replaceAll("_", " ")})`}</dd></div>
          <div><dt>Outcome</dt><dd>{rowLabel({ status: "decided", route: decision.route, decision_status: decision.status })}</dd></div>
          {ticket && <div><dt>Helpdesk</dt><dd>Ticket #{ticket.external_id}</dd></div>}
          {result?.cost_cents != null && <div><dt>Agent cost</dt><dd>{Number(result.cost_cents).toFixed(0)} cents</dd></div>}
        </dl>
        {approval?.status === "pending" && (me.role === "approver"
          ? <Approve approval={approval} onDone={() => { load(); onChanged(); }} />
          : <p className="approve">Waiting for an approver: {money(approval.credit_minor)}, {(REASON[approval.reason] || "").toLowerCase()}.</p>)}
        {approval && approval.status !== "pending" &&
          <p className="muted">{approval.status === "approved" ? "Approved" : "Rejected"} by {approval.decided_by}, {when(approval.decided_at)}</p>}
      </>}

      {ds && <section className="message">
        <h3>What the customer wrote</h3>
        <blockquote>{ds.message}</blockquote>
      </section>}

      {d.followup && <section><h3>Follow-up sent to the customer</h3><pre className="doc">{d.followup}</pre></section>}
      {result?.customer_reply && <section><h3>Reply sent to the customer</h3><pre className="doc">{result.customer_reply}</pre></section>}
      {result?.internal_note && <details><summary>Internal note from the agents</summary><pre className="doc">{result.internal_note}</pre></details>}

      {events.length > 0 && <section>
        <h3>Timeline</h3>
        <ol className="timeline">
          {events.map((e, i) => <li key={i} className={e.kind.endsWith("error") || e.kind === "dispute.failed" ? "bad" : ""}>
            <span>{EVENT[e.kind] || e.kind}</span><time>{when(e.at)}</time>
          </li>)}
        </ol>
      </section>}
    </section>
  );
}

// ------------------------------------------------------------------ file a dispute
function NewDispute({ onClose, onFiled }) {
  const [customers, setCustomers] = useState([]);
  const [customer, setCustomer] = useState("");
  const [invoices, setInvoices] = useState([]);
  const [invoice, setInvoice] = useState("");
  const [message, setMessage] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => { api.customers().then((r) => setCustomers(r.customers)); }, []);
  useEffect(() => { setInvoice(""); if (customer) api.invoices(customer).then((r) => setInvoices(r.invoices)); }, [customer]);
  async function submit(e) {
    e.preventDefault();
    setBusy(true); setErr("");
    try { const r = await api.file({ customer_id: customer, invoice_id: invoice, message }); onFiled(r.dispute_id); }
    catch (x) { setErr(x.status === 429 ? "Your company has reached today's limit for new disputes." : x.message); }
    finally { setBusy(false); }
  }
  return (
    <div className="scrim" role="dialog" aria-modal="true" aria-labelledby="nd-title">
      <form className="sheet" onSubmit={submit}>
        <h2 id="nd-title">File a dispute for a customer</h2>
        <label>Customer
          <select value={customer} onChange={(e) => setCustomer(e.target.value)} required>
            <option value="">Choose a customer</option>
            {customers.map((c) => <option key={c.id} value={c.id}>{c.name || c.id}</option>)}
          </select>
        </label>
        <label>Invoice
          <select value={invoice} onChange={(e) => setInvoice(e.target.value)} required disabled={!customer}>
            <option value="">{customer ? "Choose an invoice" : "Choose a customer first"}</option>
            {invoices.map((i) => <option key={i.id} value={i.id}>{i.number || i.id}, {i.date}, {money(i.total_minor)}</option>)}
          </select>
        </label>
        <label>What the customer says
          <textarea rows={5} value={message} onChange={(e) => setMessage(e.target.value)} required maxLength={4000} />
        </label>
        {err && <p className="error" role="alert">{err}</p>}
        <div className="row">
          <button className="primary" disabled={busy}>{busy ? "Filing…" : "File dispute"}</button>
          <button type="button" className="quiet" onClick={onClose}>Cancel</button>
        </div>
      </form>
    </div>
  );
}

// ------------------------------------------------------------------ desk
function Desk({ me, onOut }) {
  const [rows, setRows] = useState(null);
  const [sel, setSel] = useState(null);
  const [filing, setFiling] = useState(false);
  const [filter, setFilter] = useState("all");
  const load = useCallback(() => api.disputes().then((r) => setRows(r.disputes)), []);
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, [load]);
  const shown = useMemo(() => (rows || []).filter((r) => filter === "all" || tone(r) === filter), [rows, filter]);
  const waiting = (rows || []).filter((r) => tone(r) === "wait").length;
  useEffect(() => { if (!sel && shown.length) setSel(shown[0].dispute_id); }, [shown, sel]);

  return (
    <div className="desk">
      <header className="bar">
        <h1>Dispute desk</h1>
        <span className="who">{me.name}, {me.tenant} ({me.role === "approver" ? "approver" : "support"})</span>
        <button className="primary" onClick={() => setFiling(true)}>File a dispute</button>
        <button className="quiet" onClick={async () => { await api.logout(); onOut(); }}>Sign out</button>
      </header>
      <nav className="filters" aria-label="Filter disputes">
        {[["all", "All"], ["wait", `Waiting for approval${waiting ? ` (${waiting})` : ""}`], ["busy", "In progress"], ["bad", "Needs a person"], ["done", "Closed"]]
          .map(([k, l]) => <button key={k} aria-pressed={filter === k} onClick={() => setFilter(k)}>{l}</button>)}
      </nav>
      <div className="panes">
        <ul className="list" aria-label="Disputes">
          {rows === null && <li className="muted pad">Loading…</li>}
          {rows && shown.length === 0 && <li className="muted pad">{filter === "all"
            ? "No disputes yet. File one, or wait for customers to use the in-app widget." : "Nothing here."}</li>}
          {shown.map((r) => (
            <li key={r.dispute_id}>
              <button className={`item ${sel === r.dispute_id ? "on" : ""}`} onClick={() => setSel(r.dispute_id)}>
                <span className={`dot ${tone(r)}`} aria-hidden="true" />
                <span className="what">
                  <span className="subj">{r.subject}</span>
                  <span className="muted small meta"><span>{r.customer_id}</span><span>{CHANNEL[r.channel]}</span><span>{when(r.created_at)}</span></span>
                </span>
                <span className="amt fig">{r.credit_minor ? money(r.credit_minor) : ""}<em>{rowLabel(r)}</em></span>
              </button>
            </li>
          ))}
        </ul>
        {sel ? <Detail key={sel} id={sel} me={me} onChanged={load} /> : <section className="detail"><p className="muted">Choose a dispute.</p></section>}
      </div>
      {filing && <NewDispute onClose={() => setFiling(false)} onFiled={(id) => { setFiling(false); load(); setSel(id); setFilter("all"); }} />}
    </div>
  );
}

export default function App() {
  const [me, setMe] = useState(undefined);
  useEffect(() => { api.session().then(setMe).catch(() => setMe(null)); }, []);
  if (me === undefined) return null;
  return me ? <Desk me={me} onOut={() => setMe(null)} /> : <Login onIn={setMe} />;
}
