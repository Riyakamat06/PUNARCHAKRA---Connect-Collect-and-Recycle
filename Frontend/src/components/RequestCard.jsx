import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import * as rs from "../services/requestService";
import ChatPanel from "./ChatPanel";
import Timeline from "./Timeline";
import ErrorMessage from "./ErrorMessage";
import { rid, stat, label, rupee, cap, fmtDate } from "../utils";

// Statuses: REQUESTED, COUNTER_OFFER, ACCEPTED, PICKED_UP, PAID, REJECTED, CANCELLED
export default function RequestCard({ r, role, onChanged }) {
  const id = rid(r);
  const s = stat(r);
  const isDealer = role === "DEALER";
  const [detail, setDetail] = useState(null); // GET /requests/{id}: weight_record, payment, mismatch_review, rating
  const [open, setOpen] = useState(null); // "chat" | "timeline" | null
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [kg, setKg] = useState("");
  const [note, setNote] = useState("");
  const [stars, setStars] = useState(5);
  const [review, setReview] = useState("");

  // The list does not carry actual_kg or payment, so load the detail and refresh it when status changes.
  useEffect(() => {
    let off = false;
    rs.getRequest(id)
      .then((d) => !off && setDetail(d))
      .catch(() => {});
    return () => {
      off = true;
    };
  }, [id, s, r.counter_rate]);

  const d = { ...r, ...(detail || {}) };
  const wr = d.weight_record || null;
  const payment = d.payment || null;
  const actualKg = wr?.actual_kg ?? d.actual_kg ?? null;

  async function run(fn) {
    setBusy(true);
    setErr("");
    try {
      await fn();
      onChanged && onChanged();
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }
  const act = (name, body) => run(() => rs.action(id, name, body));

  const pending = s === "REQUESTED";
  const counter = s === "COUNTER_OFFER";
  const accepted = s === "ACCEPTED";
  const pickedUp = s === "PICKED_UP";
  const paid = s === "PAID" || !!payment;
  // Seller must answer the weight when picked up, a weight record exists and no response yet.
  const needsWeight = !isDealer && pickedUp && !!wr && (wr.seller_response === null || wr.seller_response === undefined);
  const rate = d.agreed_rate ?? d.counter_rate ?? d.offered_rate;
  const toggle = (k) => setOpen(open === k ? null : k);

  const doPickup = () => {
    const n = Number(kg);
    if (!n || n <= 0) return setErr("Enter the actual weight in kg (more than 0).");
    act("pickup", { actual_kg: n });
  };

  const doRating = () => run(() => rs.rate(id, Number(stars), review));

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <strong>
          {cap(d.category || "Request")} · {d.listing_weight_kg ?? wr?.estimated_kg ?? "?"} kg
        </strong>
        <span className="badge">{label(s)}</span>
      </div>

      <div className="muted">
        {isDealer ? d.seller_name && `Seller: ${d.seller_name}` : d.business_name && `Dealer: ${d.business_name}`}
        {d.window_start && ` · Window ${d.window_start}–${d.window_end}`}
        {d.preferred_date && ` · ${d.preferred_date}`}
      </div>
      <div>
        Rate: {rupee(rate)} / kg
        {actualKg != null && ` · Actual weight: ${actualKg} kg`}
      </div>
      {d.cancel_note && <div className="muted">Cancel note: {d.cancel_note}</div>}
      {payment && (
        <div className="success">
          Paid via {label(payment.method)}
          {payment.reference ? ` (ref ${payment.reference})` : ""}
          {payment.amount != null ? ` · ${rupee(payment.amount)}` : ""}
        </div>
      )}

      <ErrorMessage msg={err} />

      <div className="row" style={{ marginTop: 10 }}>
        {isDealer && pending && (
          <>
            <button disabled={busy} onClick={() => act("accept")}>Accept</button>
            <button className="danger" disabled={busy} onClick={() => act("reject")}>Reject</button>
            <button className="secondary" onClick={() => toggle("chat")}>Counter-offer</button>
          </>
        )}
        {!isDealer && pending && (
          <button className="secondary" disabled={busy} onClick={() => act("withdraw")}>Withdraw</button>
        )}
        {counter && <button className="secondary" onClick={() => toggle("chat")}>View counter-offer / chat</button>}
        {!isDealer && (accepted || pickedUp) && !paid && !needsWeight && (
          <Link className="btn" to={`/requests/${id}/payment`}>Pay</Link>
        )}
        <button className="secondary" onClick={() => toggle("chat")}>Chat</button>
        <button className="secondary" onClick={() => toggle("timeline")}>Timeline</button>
      </div>

      {isDealer && accepted && (
        <div className="row" style={{ marginTop: 10 }}>
          <input
            style={{ maxWidth: 180 }}
            type="number"
            min="0"
            step="0.01"
            placeholder="Actual kg"
            value={kg}
            onChange={(e) => setKg(e.target.value)}
          />
          <button disabled={busy} onClick={doPickup}>Mark picked up</button>
        </div>
      )}

      {needsWeight && (
        <div className="warn">
          The dealer recorded {actualKg != null ? `${actualKg} kg` : "a weight"}
          {wr?.estimated_kg != null ? ` (you estimated ${wr.estimated_kg} kg` : ""}
          {wr?.difference_pct != null ? `, ${Number(wr.difference_pct).toFixed(1)}% difference` : ""}
          {wr?.estimated_kg != null ? ")" : ""}. Do you agree?
          <div className="row" style={{ marginTop: 8 }}>
            <button disabled={busy} onClick={() => act("weight-response", { response: "AGREE" })}>Agree</button>
            <button className="danger" disabled={busy} onClick={() => act("weight-response", { response: "DISAGREE" })}>
              Disagree
            </button>
          </div>
        </div>
      )}
      {d.mismatch_review && <div className="muted">Weight dispute is with the admin for review.</div>}

      {accepted && !paid && (
        <div className="row" style={{ marginTop: 10 }}>
          <input
            style={{ flex: 1 }}
            placeholder="Cancellation note (optional)"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <button className="danger" disabled={busy} onClick={() => act("cancel", { note: note || undefined })}>
            Cancel pickup
          </button>
        </div>
      )}

      {!isDealer && paid && !d.rating && (
        <div className="row" style={{ marginTop: 10 }}>
          <select style={{ maxWidth: 110 }} value={stars} onChange={(e) => setStars(e.target.value)}>
            {[5, 4, 3, 2, 1].map((n) => (
              <option key={n} value={n}>{n} ★</option>
            ))}
          </select>
          <input
            style={{ flex: 1 }}
            placeholder="Review (optional)"
            value={review}
            onChange={(e) => setReview(e.target.value)}
          />
          <button disabled={busy} onClick={doRating}>Rate dealer</button>
        </div>
      )}
      {d.rating && <div className="muted">Rated {d.rating.stars ?? d.rating} ★</div>}

      {open === "chat" && <ChatPanel request={d} role={role} onChanged={onChanged} />}
      {open === "timeline" && <Timeline requestId={id} />}
      <div className="muted" style={{ marginTop: 6 }}>{fmtDate(d.created_at)}</div>
    </div>
  );
}