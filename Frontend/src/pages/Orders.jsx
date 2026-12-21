import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { myRequests, dealerInbox } from "../services/requestService";
import { useAuth } from "../context/AuthContext";
import Timeline from "../components/Timeline";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { rid, stat, label, rupee, cap, fmtDate } from "../utils";

const STEPS = [
  ["REQUESTED", "Requested"],
  ["ACCEPTED", "Accepted"],
  ["PICKED_UP", "Picked up"],
  ["PAID", "Paid"],
];
const FILTERS = ["ALL", "REQUESTED", "COUNTER_OFFER", "ACCEPTED", "PICKED_UP", "PAID", "REJECTED", "CANCELLED"];

function Stepper({ status }) {
  const ended = status === "REJECTED" || status === "CANCELLED";
  const idx = status === "COUNTER_OFFER" ? 0 : STEPS.findIndex((x) => x[0] === status);
  return (
    <div>
      <div className="steps">
        {STEPS.map(([key, text], i) => (
          <div key={key} className={`step ${!ended && i <= idx ? "done" : ""} ${!ended && i === idx ? "current" : ""}`}>
            {text}
          </div>
        ))}
      </div>
      {status === "COUNTER_OFFER" && <div className="warn">A counter-offer is waiting for the seller's decision.</div>}
      {ended && <div className="error">This request was {status.toLowerCase()}.</div>}
    </div>
  );
}

function OrderCard({ r, isDealer }) {
  const id = rid(r);
  const s = stat(r);
  const [open, setOpen] = useState(false);
  const rate = r.agreed_rate ?? r.counter_rate ?? r.offered_rate;
  return (
    <div className="card">
      <div className="row" style={{ justifyContent: "space-between" }}>
        <strong>
          #{id} · {cap(r.category || "Request")} · {r.listing_weight_kg ?? "?"} kg
        </strong>
        <span className="badge">{label(s)}</span>
      </div>
      <div className="muted">
        {isDealer ? r.seller_name && `Seller: ${r.seller_name}` : r.business_name && `Dealer: ${r.business_name}`}
        {r.preferred_date && ` · ${r.preferred_date}`}
        {r.window_start && ` · ${r.window_start}–${r.window_end}`}
      </div>
      <div>Rate: {rupee(rate)} / kg</div>
      <Stepper status={s} />
      <div className="row" style={{ marginTop: 10 }}>
        <button className="secondary" onClick={() => setOpen(!open)}>{open ? "Hide timeline" : "Show timeline"}</button>
        {!isDealer && s === "PICKED_UP" && <Link className="btn" to={`/requests/${id}/payment`}>Go to payment</Link>}
      </div>
      {open && <Timeline requestId={id} />}
      <div className="muted" style={{ marginTop: 6 }}>{fmtDate(r.created_at)}</div>
    </div>
  );
}

export default function Orders() {
  const { user } = useAuth();
  const isDealer = user.role === "DEALER";
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");
  const [filter, setFilter] = useState("ALL");

  const load = useCallback(() => {
    (isDealer ? dealerInbox() : myRequests()).then(setItems).catch((e) => setErr(e.message));
  }, [isDealer]);

  useEffect(load, [load]);

  const shown = (items || []).filter((r) => filter === "ALL" || stat(r) === filter);

  return (
    <>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h2>Orders &amp; status tracking</h2>
        <select style={{ maxWidth: 200 }} value={filter} onChange={(e) => setFilter(e.target.value)}>
          {FILTERS.map((x) => (
            <option key={x} value={x}>{x === "ALL" ? "All statuses" : label(x)}</option>
          ))}
        </select>
      </div>
      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {items && shown.length === 0 && <p className="muted">No orders to show.</p>}
      {shown.map((r) => <OrderCard key={rid(r)} r={r} isDealer={isDealer} />)}
    </>
  );
}