import { useCallback, useEffect, useState } from "react";
import { reviews, decide } from "../services/adminService";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { cap, rupee } from "../utils";

function ReviewCard({ r, onDone }) {
  const id = r.review_id ?? r.id;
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
        Weight mismatch · request #{r.request_id ?? id} · {cap(r.category || "")}
      </strong>
      <div className="muted">
        Estimated {r.weight_kg ?? r.estimated_kg ?? "?"} kg · Dealer says {r.actual_kg ?? "?"} kg · Rate {rupee(r.rate ?? r.agreed_rate)}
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

export default function AdminDashboard() {
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    reviews().then(setItems).catch((e) => setErr(e.message));
  }, []);

  useEffect(load, [load]);

  return (
    <>
      <h2>Weight reviews</h2>
      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {items && items.length === 0 && <p className="muted">No reviews waiting.</p>}
      {items && items.map((r) => <ReviewCard key={r.review_id ?? r.id} r={r} onDone={load} />)}
    </>
  );
}