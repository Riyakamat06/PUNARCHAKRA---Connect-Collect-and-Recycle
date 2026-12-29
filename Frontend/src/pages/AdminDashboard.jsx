import { useCallback, useEffect, useState } from "react";
import { reviews, decide, auditLog, verifyDealer } from "../services/adminService";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { cap } from "../utils";

function ReviewCard({ r, onDone }) {
  const id = r.request_id;
  const [note, setNote] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function go(decision) {
    setBusy(true);
    setErr("");
    try {
      await decide(id, decision, note.trim());
      onDone();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card">
      <strong>
        Weight mismatch · request #{id} · {cap(r.category || "")}
      </strong>
      <div className="muted">
        Estimated {r.estimated_kg ?? "?"} kg · Dealer says {r.actual_kg ?? "?"} kg · Difference {r.difference_pct ?? "?"}%
        {r.business_name && ` · ${r.business_name}`}
      </div>
      <ErrorMessage msg={err} />
      <label>Note</label>
      <textarea rows="2" value={note} onChange={(e) => setNote(e.target.value)} />
      <div className="row" style={{ marginTop: 10 }}>
        <button disabled={busy} onClick={() => go("APPROVE_DEALER_WEIGHT")}>Approve dealer weight</button>
        <button className="danger" disabled={busy} onClick={() => go("CANCEL_PICKUP")}>Cancel pickup</button>
      </div>
    </div>
  );
}

function VerifyDealer({ onDone }) {
  const [id, setId] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  async function go() {
    setMsg("");
    setErr("");
    try {
      await verifyDealer(id.trim());
      setMsg(`Dealer #${id.trim()} is now verified.`);
      setId("");
      onDone();
    } catch (e) {
      setErr(e.message);
    }
  }

  return (
    <div className="card">
      <strong>Verify dealer (needed for e-waste)</strong>
      <ErrorMessage msg={err} />
      {msg && <p className="muted">{msg}</p>}
      <label>Dealer ID</label>
      <input type="number" min="1" value={id} onChange={(e) => setId(e.target.value)} />
      <div className="row" style={{ marginTop: 10 }}>
        <button disabled={!id.trim()} onClick={go}>Verify</button>
      </div>
    </div>
  );
}

function AuditLog({ rows }) {
  return (
    <>
      <h2>Audit log</h2>
      {!rows && <Loading />}
      {rows && rows.length === 0 && <p className="muted">No entries yet.</p>}
      {rows && rows.length > 0 && (
        <table>
          <thead>
            <tr><th>#</th><th>Time</th><th>User</th><th>Action</th><th>Item</th><th>Details</th></tr>
          </thead>
          <tbody>
            {rows.map((a) => (
              <tr key={a.log_id}>
                <td>{a.log_id}</td>
                <td>{String(a.created_at ?? "").replace("T", " ").slice(0, 19)}</td>
                <td>{a.actor_id}</td>
                <td>{a.action}</td>
                <td>{a.entity_type} {a.entity_id || ""}</td>
                <td>{a.details || ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}

export default function AdminDashboard() {
  const [items, setItems] = useState(null);
  const [log, setLog] = useState(null);
  const [err, setErr] = useState("");

  const loadLog = useCallback(() => {
    auditLog().then(setLog).catch(() => setLog([]));
  }, []);

  const load = useCallback(() => {
    reviews().then(setItems).catch((e) => setErr(e.message));
    loadLog();
  }, [loadLog]);

  useEffect(load, [load]);

  return (
    <>
      <h2>Weight reviews</h2>
      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {items && items.length === 0 && <p className="muted">No reviews waiting.</p>}
      {items && items.map((r) => <ReviewCard key={r.request_id} r={r} onDone={load} />)}
      <h2>Dealer verification</h2>
      <VerifyDealer onDone={loadLog} />
      <AuditLog rows={log} />
    </>
  );
}