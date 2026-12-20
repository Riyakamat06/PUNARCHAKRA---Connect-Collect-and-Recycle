import { useState } from "react";
import { Link } from "react-router-dom";
import * as rs from "../services/requestService";
import ChatPanel from "./ChatPanel";
import Timeline from "./Timeline";
import ErrorMessage from "./ErrorMessage";
import { rid, stat, label, rupee, cap, fmtDate } from "../utils";

export default function RequestCard({ r, role, onChanged }) {
  const id = rid(r);
  const s = stat(r);
  const isDealer = role === "DEALER";
  const [open, setOpen] = useState(null); // "chat" | "timeline" | null
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [kg, setKg] = useState("");
  const [note, setNote] = useState("");
  const [stars, setStars] = useState(5);
  const [review, setReview] = useState("");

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

  const pending = ["REQUESTED", "PENDING", "SENT"].includes(s);
  const counter = s.includes("COUNTER");
  const accepted = ["ACCEPTED", "SCHEDULED"].includes(s);
  const pickedUp = s.includes("PICKED");
  const paid = s === "PAID" || !!r.payment;
  const needsWeight = !isDealer && (r.weight_response_required || s.includes("WEIGHT"));
  const rate = r.agreed_rate ?? r.counter_rate ?? r.rate;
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
          {cap(r.category || "Request")} · {r.weight_kg ?? "?"} kg
        </strong>
        <span className="badge">{label(s)}</span>
      </div>

      <div className="muted">
        {isDealer ? r.seller_name && `Seller: ${r.seller_name}` : r.business_name && `Dealer: ${r.business_name}`}
        {r.window_start && ` · Window ${r.window_start}–${r.window_end}`}
        {r.preferred_date && ` · ${r.preferred_date}`}
      </div>
      <div>
        Rate: {rupee(rate)} / kg
        {r.actual_kg != null && ` · Actual weight: ${r.actual_kg} kg`}
      </div>
      {r.payment && (
        <div className="success">
          Paid via {label(r.payment.method)}
          {r.payment.reference ? ` (ref ${r.payment.reference})` : ""}
          {r.payment.amount != null ? ` · ${rupee(r.payment.amount)}` : ""}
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
          The dealer recorded a different weight{r.actual_kg != null ? ` (${r.actual_kg} kg)` : ""}. Do you agree?
          <div className="row" style={{ marginTop: 8 }}>
            <button disabled={busy} onClick={() => act("weight-response", { response: "AGREE" })}>Agree</button>
            <button className="danger" disabled={busy} onClick={() => act("weight-response", { response: "DISAGREE" })}>
              Disagree
            </button>
          </div>
        </div>
      )}

      {(accepted || pickedUp) && !paid && (
        <div className="row" style={{ marginTop: 10 }}>
          <input
            style={{ flex: 1 }}
            placeholder="Cancellation note (optional)"
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <button className="danger" disabled={busy || pickedUp} onClick={() => act("cancel", { note: note || undefined })}>
            Cancel pickup
          </button>
        </div>
      )}

      {!isDealer && paid && !r.rating && (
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
      {r.rating && <div className="muted">Rated {r.rating.stars ?? r.rating} ★</div>}

      {open === "chat" && <ChatPanel request={r} role={role} onChanged={onChanged} />}
      {open === "timeline" && <Timeline requestId={id} />}
      <div className="muted" style={{ marginTop: 6 }}>{fmtDate(r.created_at)}</div>
    </div>
  );
}