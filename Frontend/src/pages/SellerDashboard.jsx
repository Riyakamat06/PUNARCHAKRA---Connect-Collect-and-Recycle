import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { myListings } from "../services/listingService";
import { fileUrl } from "../services/api";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { cap, label } from "../utils";

export default function SellerDashboard() {
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    myListings().then(setItems).catch((e) => setErr(e.message));
  }, []);

  return (
    <>
      <div className="row" style={{ justifyContent: "space-between" }}>
        <h2>My listings</h2>
        <Link className="btn" to="/seller/new">+ New listing</Link>
      </div>
      <ErrorMessage msg={err} />
      {!items && !err && <Loading />}
      {items && items.length === 0 && <p className="muted">You have no listings yet. Create your first one.</p>}
      {items &&
        items.map((l) => (
          <div className="card row" key={l.listing_id}>
            {l.photos?.[0] && <img className="thumb" src={fileUrl(l.photos[0])} alt="scrap" />}
            <div style={{ flex: 1 }}>
              <strong>{cap(l.category)} · {l.weight_kg} kg</strong>
              <div className="muted">
                {l.preferred_date} · <span className="badge">{label(l.status)}</span>
              </div>
            </div>
            <Link className="btn secondary" to={`/seller/listings/${l.listing_id}/dealers`}>Find dealers</Link>
          </div>
        ))}
    </>
  );
}