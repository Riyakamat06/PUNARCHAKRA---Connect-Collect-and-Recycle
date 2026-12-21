import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { getDealers, getListing, sendRequests } from "../services/listingService";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { rupee, label } from "../utils";

const PAGE = 10;
const pct = (v) => Math.max(0, Math.min(100, Number(v) <= 1 ? Number(v) * 100 : Number(v)));
const sumKeys = (obj, re) =>
  Object.entries(obj || {})
    .filter(([k]) => re.test(k))
    .reduce((a, [, v]) => a + Number(v || 0), 0);

// Empty-result messages EM-01 to EM-05 (Gate 1, section 10.1)
function EmptyResult({ kind, listing, removed, activeFilters, onClear }) {
  const removedList = Object.entries(removed || {}).filter(([, v]) => Number(v) > 0);
  return (
    <div className="card">
      {kind === "EM-02" && (
        <>
          <h3>No dealers match your filters</h3>
          <p>These filters removed every dealer: <strong>{activeFilters.join(", ")}</strong>.</p>
          <button onClick={onClear}>Clear filters</button>
        </>
      )}
      {kind === "EM-03" && (
        <>
          <h3>No verified dealer in range</h3>
          <p>E-waste is taken only by verified dealers, and no verified dealer is in range of your listing.</p>
        </>
      )}
      {kind === "EM-04" && (
        <>
          <h3>Your listing is too heavy for every dealer</h3>
          <p>
            Your estimated weight{listing?.weight_kg ? ` (${listing.weight_kg} kg)` : ""} is larger than the capacity of every dealer
            in range. Try reducing the weight or splitting the listing into smaller ones.
          </p>
        </>
      )}
      {kind === "EM-01" && (
        <>
          <h3>No dealers match your listing</h3>
          <p className="muted">Try a larger search distance, another category or another date.</p>
        </>
      )}
      {kind !== "EM-02" && removedList.length > 0 && (
        <>
          <strong>Dealers removed by each filter</strong>
          <ul>
            {removedList.map(([k, v]) => (
              <li key={k}>{label(k)}: {v}</li>
            ))}
          </ul>
        </>
      )}
      {/* EM-05 */}
      <div className="success">
        Your listing is saved and no request was sent. You can find it later under <Link to="/seller">My listings</Link>.
      </div>
    </div>
  );
}

export default function DealerResults() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [profile, setProfile] = useState("best_price");
  const [listing, setListing] = useState(null);
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [sel, setSel] = useState([]);
  const [win, setWin] = useState({ start: "10:00", end: "13:00" });
  const [busy, setBusy] = useState(false);
  const [verifiedOnly, setVerifiedOnly] = useState(false); // FL-01
  const [minPrice, setMinPrice] = useState(""); // FL-03
  const [page, setPage] = useState(1);

  useEffect(() => {
    getListing(id).then(setListing).catch(() => {});
  }, [id]);

  useEffect(() => {
    setData(null);
    setErr("");
    setSel([]);
    setPage(1);
    getDealers(id, profile).then(setData).catch((e) => setErr(e.message));
  }, [id, profile]);

  const isEwaste = /e.?waste/i.test(listing?.category || "");
  const verifiedOn = verifiedOnly || isEwaste; // FL-01 is always on for e-waste
  const all = data?.results || [];
  const total = data?.eligible_count ?? all.length;

  const filtered = all.filter(
    (d) => (!verifiedOn || d.verified) && (minPrice === "" || Number(d.rate) >= Number(minPrice))
  );
  const activeFilters = [];
  if (verifiedOn) activeFilters.push("Verified dealers only");
  if (minPrice !== "") activeFilters.push(`Minimum price ₹${minPrice}/kg`);

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE));
  const shown = filtered.slice((page - 1) * PAGE, page * PAGE);

  const clearFilters = () => {
    setVerifiedOnly(false);
    setMinPrice("");
    setPage(1);
  };

  // Which empty-result message applies?
  let emptyKind = null;
  if (data && filtered.length === 0) {
    const removed = data.removed || {};
    const removedTotal = Object.values(removed).reduce((a, v) => a + Number(v || 0), 0);
    const capCount = sumKeys(removed, /capac/i);
    if (all.length > 0) emptyKind = isEwaste && !all.some((d) => d.verified) ? "EM-03" : "EM-02";
    else if (isEwaste && sumKeys(removed, /verif|e.?waste/i) > 0) emptyKind = "EM-03";
    else if (capCount > 0 && capCount >= removedTotal) emptyKind = "EM-04";
    else emptyKind = "EM-01";
  }

  const toggle = (d) => setSel(sel.includes(d) ? sel.filter((x) => x !== d) : [...sel, d]);

  async function send() {
    setErr("");
    if (sel.length === 0) return setErr("Select at least one dealer.");
    if (!win.start || !win.end || win.start >= win.end) return setErr("Pickup window end must be after the start.");
    setBusy(true);
    try {
      await sendRequests(id, { dealer_ids: sel, window_start: win.start, window_end: win.end });
      navigate("/seller/requests");
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy(false);
    }
  }

  const warnings = [...(location.state?.warnings || []), ...(data?.warnings || [])];

  return (
    <>
      <h2>Ranked dealers</h2>
      <div className="row">
        <label style={{ margin: 0 }}>
          <input type="radio" checked={profile === "best_price"} onChange={() => setProfile("best_price")} /> Best price
        </label>
        <label style={{ margin: 0 }}>
          <input type="radio" checked={profile === "nearest_trusted"} onChange={() => setProfile("nearest_trusted")} /> Nearest &amp; trusted
        </label>
      </div>

      <div className="card" style={{ marginTop: 12 }}>
        <strong>Filters</strong>
        <div className="row">
          <label style={{ margin: 0 }}>
            <input
              type="checkbox"
              checked={verifiedOn}
              disabled={isEwaste}
              onChange={(e) => {
                setVerifiedOnly(e.target.checked);
                setPage(1);
              }}
            />{" "}
            Verified dealers only{isEwaste ? " (always on for e-waste)" : ""}
          </label>
          <div style={{ maxWidth: 200 }}>
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="Minimum price ₹/kg"
              value={minPrice}
              onChange={(e) => {
                setMinPrice(e.target.value);
                setPage(1);
              }}
            />
          </div>
          {(verifiedOnly || minPrice !== "") && (
            <button className="secondary" onClick={clearFilters}>Clear filters</button>
          )}
        </div>
      </div>

      <ErrorMessage msg={err} />
      {warnings.map((w, i) => (
        <div className="warn" key={i}>{typeof w === "string" ? w : w.message}</div>
      ))}
      {!data && !err && <Loading />}

      {data && emptyKind && (
        <EmptyResult
          kind={emptyKind}
          listing={listing}
          removed={data.removed}
          activeFilters={activeFilters}
          onClear={clearFilters}
        />
      )}

      {data && filtered.length > 0 && (
        <>
          <p className="muted">
            {activeFilters.length > 0
              ? `${filtered.length} of the best ${all.length} dealers match your filters (${total} matched in total).`
              : `Showing the best ${all.length} of ${total} matching dealers.`}
          </p>

          {shown.map((d) => (
            <div className="card" key={d.dealer_id}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <label style={{ margin: 0 }}>
                  <input type="checkbox" checked={sel.includes(d.dealer_id)} onChange={() => toggle(d.dealer_id)} />{" "}
                  <strong>#{d.rank} {d.business_name}</strong>{" "}
                  {d.verified && <span className="badge ok">Verified</span>}{" "}
                  {d.low_reliability && <span className="badge bad">Low reliability</span>}
                </label>
                <strong>Score {Number(d.score).toFixed(1)}</strong>
              </div>
              <div className="muted">
                {rupee(d.rate)} / kg · {Number(d.distance_km).toFixed(1)} km away · reliability {d.reliability ?? "-"}
              </div>
              <div className="grid" style={{ marginTop: 8 }}>
                {Object.entries(d.breakdown || {}).map(([k, v]) => (
                  <div key={k}>
                    <small>{label(k)} ({Number(v).toFixed(1)})</small>
                    <div className="bar"><div style={{ width: `${pct(v)}%` }} /></div>
                  </div>
                ))}
              </div>
            </div>
          ))}

          {pages > 1 && (
            <div className="row" style={{ justifyContent: "center", marginBottom: 14 }}>
              <button className="secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
              <span className="muted">Page {page} of {pages}</span>
              <button className="secondary" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
            </div>
          )}

          <div className="card">
            <strong>Pickup window</strong>
            <div className="row">
              <div>
                <label>From</label>
                <input type="time" value={win.start} onChange={(e) => setWin({ ...win, start: e.target.value })} />
              </div>
              <div>
                <label>To</label>
                <input type="time" value={win.end} onChange={(e) => setWin({ ...win, end: e.target.value })} />
              </div>
            </div>
            <div style={{ marginTop: 12 }}>
              <button disabled={busy} onClick={send}>
                {busy ? "Sending..." : `Send request to ${sel.length} dealer(s)`}
              </button>
            </div>
          </div>
        </>
      )}
    </>
  );
}