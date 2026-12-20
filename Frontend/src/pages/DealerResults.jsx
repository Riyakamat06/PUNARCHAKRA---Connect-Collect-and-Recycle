import { useEffect, useState } from "react";
import { useLocation, useNavigate, useParams } from "react-router-dom";
import { getDealers, sendRequests } from "../services/listingService";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { rupee } from "../utils";

const pct = (v) => Math.max(0, Math.min(100, Number(v) <= 1 ? Number(v) * 100 : Number(v)));

export default function DealerResults() {
  const { id } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [profile, setProfile] = useState("best_price");
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [sel, setSel] = useState([]);
  const [win, setWin] = useState({ start: "10:00", end: "13:00" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setData(null);
    setErr("");
    setSel([]);
    getDealers(id, profile).then(setData).catch((e) => setErr(e.message));
  }, [id, profile]);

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
  const removed = data?.removed ? Object.entries(data.removed).filter(([, v]) => v) : [];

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

      <ErrorMessage msg={err} />
      {warnings.map((w, i) => (
        <div className="warn" key={i}>{typeof w === "string" ? w : w.message}</div>
      ))}
      {!data && !err && <Loading />}

      {data && (
        <>
          <p className="muted">
            {data.eligible_count ?? data.results?.length ?? 0} eligible dealer(s)
            {removed.length > 0 && ` · filtered out: ${removed.map(([k, v]) => `${k.replace(/_/g, " ")} (${v})`).join(", ")}`}
          </p>
          {data.no_dealer_found && (
            <div className="warn">No dealer matches this listing right now. Try a larger search distance or another date.</div>
          )}
          {data.more_than_top_k && <p className="muted">More dealers matched than are shown here; only the top results are listed.</p>}

          {(data.results || []).map((d) => (
            <div className="card" key={d.dealer_id}>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <label style={{ margin: 0 }}>
                  <input type="checkbox" checked={sel.includes(d.dealer_id)} onChange={() => toggle(d.dealer_id)} />{" "}
                  <strong>#{d.rank} {d.business_name}</strong>{" "}
                  {d.verified && <span className="badge ok">Verified</span>}{" "}
                  {d.low_reliability && <span className="badge bad">Low reliability</span>}
                </label>
                <strong>Score {Number(d.score).toFixed(2)}</strong>
              </div>
              <div className="muted">
                {rupee(d.rate)} / kg · {Number(d.distance_km).toFixed(1)} km away · reliability {d.reliability ?? "-"}
              </div>
              <div className="grid" style={{ marginTop: 8 }}>
                {Object.entries(d.breakdown || {}).map(([k, v]) => (
                  <div key={k}>
                    <small>{k} ({Number(v).toFixed(2)})</small>
                    <div className="bar"><div style={{ width: `${pct(v)}%` }} /></div>
                  </div>
                ))}
              </div>
            </div>
          ))}

          {(data.results || []).length > 0 && (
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
          )}
        </>
      )}
    </>
  );
}