import { useEffect, useState } from "react";
import { get, list } from "../services/api";
import { label, rupee } from "../utils";

// Open listings from sellers that fit this dealer (GET /dealer/opportunities).
export default function SellersNearYou() {
  const [items, setItems] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    get("/dealer/opportunities")
      .then((res) => setItems(list(res, "listings")))
      .catch((e) => setErr(e.message));
  }, []);

  return (
    <section style={{ marginTop: 28 }}>
      <h2>Sellers near you</h2>
      <p className="muted">
        Open scrap listings that match your materials, service radius and capacity. The seller sends you a request
        when they pick you from their ranked dealers.
      </p>
      {err && <div className="warn">{err}</div>}
      {!items && !err && <p className="muted">Loading...</p>}
      {items && items.length === 0 && (
        <p className="muted">No matching listings right now. Check your materials, rates and service radius in your profile.</p>
      )}
      {items &&
        items.map((l) => (
          <div className="card" key={l.listing_id}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <strong>{l.seller_name}</strong>
              <span className="badge">{label(l.category)}</span>
            </div>
            <div className="muted">
              {l.listing_weight_kg} kg · {Number(l.distance_km).toFixed(1)} km away
              {l.preferred_date ? ` · pickup around ${String(l.preferred_date).slice(0, 10)}` : ""}
              {l.your_rate ? ` · your rate ${rupee(l.your_rate)}/kg` : ""}
            </div>
            {l.description && <div className="muted">{l.description}</div>}
          </div>
        ))}
    </section>
  );
}
