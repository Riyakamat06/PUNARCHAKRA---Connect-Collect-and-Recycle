import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { myRequests, dealerInbox } from "../services/requestService";
import { useAuth } from "../context/AuthContext";
import Timeline from "../components/Timeline";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { rid, stat, label, rupee, cap, fmtDate } from "../utils";

const PAGE = 10;
const STEPS = [
  ["REQUESTED", "Requested"],
  ["ACCEPTED", "Accepted"],
  ["PICKED_UP", "Picked up"],
  ["PAID", "Paid"],
];
const FILTERS = ["ALL", "REQUESTED", "COUNTER_OFFER", "ACCEPTED", "PICKED_UP", "PAID", "REJECTED", "CANCELLED"];
const dayOf = (r) => String(r.created_at || r.preferred_date || "").slice(0, 10);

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
        {s === "PICKED_UP" && <Link className="btn" to={`/requests/${id}/payment`}>{isDealer ? "Record payment" : "Go to payment"}</Link>}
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
  const [status, setStatus] = useState("ALL");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [page, setPage] = useState(1);

  const load = useCallback(() => {
    (isDealer ? dealerInbox() : myRequests()).then(setItems).catch((e) => setErr(e.message));
  }, [isDealer]);

  useEffect(load, [load]);

  // FC-09: status + date range
  const filtered = (items || []).filter((r) => {
    const day = dayOf(r);
    return (status === "ALL" || stat(r) === status) && (!from || day >= from) && (!to || day <= to);
  });
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE));
  const shown = filtered.slice((page - 1) * PAGE, page * PAGE);
  const filtering = status !== "ALL" || from || to;
  const clear = () => {
    setStatus("ALL");
    setFrom("");
    setTo("");
    setPage(1);
  };

  return (
    <>
      <h2>Pickup history &amp; tracking</h2>

      <div className="card">
        <div className="grid">
          <div>
            <label>Status</label>
            <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
              {FILTERS.map((x) => (
                <option key={x} value={x}>{x === "ALL" ? "All statuses" : label(x)}</option>
              ))}
            </select>
          </div>
          <div>
            <label>From date</label>
            <input type="date" value={from} onChange={(e) => { setFrom(e.target.value); setPage(1); }} />
          </div>
          <div>
            <label>To date</label>
            <input type="date" value={to} onChange={(e) => { setTo(e.target.value); setPage(1); }} />
          </div>
        </div>
        {filtering && (
          <div style={{ marginTop: 10 }}>
            <button className="secondary" onClick={clear}>Clear filters</button>
          </div>
        )}
      </div>

      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {/* EM-06 */}
      {items && items.length === 0 && (
        <div className="card">
          <h3>No pickups yet</h3>
          <p className="muted">Your pickups will appear here once a request is sent.</p>
        </div>
      )}
      {items && items.length > 0 && filtered.length === 0 && (
        <div className="card">
          <h3>No pickups match these filters</h3>
          <button onClick={clear}>Clear filters</button>
        </div>
      )}
      {filtered.length > 0 && (
        <p className="muted">
          Showing {shown.length} of {filtered.length} pickup(s).
        </p>
      )}
      {shown.map((r) => <OrderCard key={rid(r)} r={r} isDealer={isDealer} />)}

      {pages > 1 && (
        <div className="row" style={{ justifyContent: "center" }}>
          <button className="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span className="muted">Page {page} of {pages}</span>
          <button className="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      )}
    </>
  );
}