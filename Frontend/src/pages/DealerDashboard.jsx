import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { dealerInbox } from "../services/requestService";
import { useAuth } from "../context/AuthContext";
import RequestCard from "../components/RequestCard";
import SellersNearYou from "../components/SellersNearYou";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { rid } from "../utils";

export default function DealerDashboard() {
  const { dealer } = useAuth();
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    dealerInbox().then(setItems).catch((e) => setErr(e.message));
  }, []);

  useEffect(load, [load]);

  return (
    <>
      <h2>Dealer inbox</h2>
      {!dealer && (
        <div className="warn">
          Your dealer profile is not set up yet. <Link to="/dealer/profile">Complete your profile</Link> to receive requests.
        </div>
      )}
      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {items && items.length === 0 && <p className="muted">No requests yet.</p>}
      {items && items.map((r) => <RequestCard key={rid(r)} r={r} role="DEALER" onChanged={load} />)}
      <SellersNearYou />
    </>
  );
}