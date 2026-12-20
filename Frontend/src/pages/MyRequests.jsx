import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { myRequests } from "../services/requestService";
import RequestCard from "../components/RequestCard";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { rid } from "../utils";

export default function MyRequests() {
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    myRequests().then(setItems).catch((e) => setErr(e.message));
  }, []);

  useEffect(load, [load]);

  return (
    <>
      <h2>My requests</h2>
      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {items && items.length === 0 && (
        <p className="muted">
          No requests yet. <Link to="/seller">Pick a listing</Link> and send it to dealers.
        </p>
      )}
      {items && items.map((r) => <RequestCard key={rid(r)} r={r} role="SELLER" onChanged={load} />)}
    </>
  );
}