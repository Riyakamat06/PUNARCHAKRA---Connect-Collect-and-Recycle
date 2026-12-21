import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { getRequest, pay } from "../services/requestService";
import { useAuth } from "../context/AuthContext";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { cap, rupee, stat } from "../utils";

export default function Payment() {
  const { id } = useParams();
  const { user } = useAuth();
  const [r, setR] = useState(null);
  const [method, setMethod] = useState("CASH");
  const [reference, setReference] = useState("");
  const [err, setErr] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getRequest(id).then(setR).catch((e) => setErr(e.message));
  }, [id]);

  const back = user?.role === "DEALER" ? "/dealer" : "/seller/requests";

  if (done)
    return (
      <div className="card" style={{ maxWidth: 480, margin: "30px auto" }}>
        <div className="success">Payment saved. Thank you!</div>
        <Link className="btn" to={back}>Back to requests</Link>
      </div>
    );
  if (!r) return err ? <ErrorMessage msg={err} /> : <Loading />;

  const s = stat(r);
  const wr = r.weight_record || null;
  const kg = wr?.actual_kg ?? r.actual_kg ?? wr?.estimated_kg ?? r.listing_weight_kg;
  const rate = r.agreed_rate ?? r.counter_rate ?? r.offered_rate;
  const total = Number(kg) * Number(rate);

  // Payment opens only after the offer is accepted AND the pickup is done.
  if (s !== "PICKED_UP")
    return (
      <div className="card" style={{ maxWidth: 480, margin: "30px auto" }}>
        <h2>Payment</h2>
        {s === "PAID" ? (
          <div className="success">This request is already paid.</div>
        ) : (
          <div className="warn">
            Payment opens after the offer is accepted and the dealer has completed the pickup. Current status:{" "}
            <strong>{s.replace(/_/g, " ").toLowerCase()}</strong>.
          </div>
        )}
        <Link className="btn" to={back}>Back to requests</Link>
      </div>
    );

  async function submit(e) {
    e.preventDefault();
    setErr("");
    if (method !== "CASH" && !reference.trim()) return setErr("A reference is required for UPI and bank transfer.");
    setBusy(true);
    try {
      await pay(id, { method, reference: reference.trim() || undefined });
      setDone(true);
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" style={{ maxWidth: 480, margin: "20px auto" }} onSubmit={submit}>
      <h2>Payment</h2>
      <p>
        {cap(r.category)} · {kg ?? "?"} kg × {rupee(rate)} / kg
      </p>
      <h3>Total: {isNaN(total) ? "-" : rupee(total)}</h3>
      <ErrorMessage msg={err} />

      <label>Method</label>
      <select value={method} onChange={(e) => setMethod(e.target.value)}>
        <option value="CASH">Cash</option>
        <option value="UPI">UPI</option>
        <option value="BANK_TRANSFER">Bank transfer</option>
      </select>

      <label>Reference {method === "CASH" ? "(optional)" : "(required)"}</label>
      <input value={reference} onChange={(e) => setReference(e.target.value)} placeholder="Transaction / UTR number" />

      <div style={{ marginTop: 14 }}>
        <button disabled={busy}>{busy ? "Saving..." : "Save payment"}</button>
      </div>
      <p className="muted">Payments are only recorded here; no money moves through PickWise.</p>
    </form>
  );
}