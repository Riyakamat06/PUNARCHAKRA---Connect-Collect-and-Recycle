import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getCategories } from "../services/listingService";
import { saveProfile, saveRate } from "../services/dealerService";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { DAYS, cap, rupee } from "../utils";

export default function DealerProfile() {
  const { dealer, refresh } = useAuth();
  const [cats, setCats] = useState(null);
  const [f, setF] = useState({
    business_name: dealer?.business_name ?? "",
    latitude: dealer?.latitude ?? "",
    longitude: dealer?.longitude ?? "",
    radius_km: dealer?.radius_km ?? dealer?.service_radius_km ?? "10",
    capacity_kg: dealer?.capacity_kg ?? dealer?.capacity ?? "",
    open_days: dealer?.open_days ?? [0, 1, 2, 3, 4],
  });
  const [rates, setRates] = useState({}); // values typed in the boxes
  const [saved, setSaved] = useState([]); // rates returned by the backend
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  useEffect(() => {
    getCategories()
      .then((c) => setCats(c.filter((x) => x.is_active !== false)))
      .catch((e) => {
        setErr(e.message);
        setCats([]);
      });
  }, []);

  const toggleDay = (d) =>
    setF({ ...f, open_days: f.open_days.includes(d) ? f.open_days.filter((x) => x !== d) : [...f.open_days, d].sort() });

  async function submit(e) {
    e.preventDefault();
    setErr("");
    setOk("");
    const lat = Number(f.latitude), lon = Number(f.longitude), radius = Number(f.radius_km), cap_kg = Number(f.capacity_kg);
    if (!f.business_name.trim()) return setErr("Business name is required.");
    if (f.latitude === "" || isNaN(lat) || lat < -90 || lat > 90) return setErr("Latitude must be between -90 and 90.");
    if (f.longitude === "" || isNaN(lon) || lon < -180 || lon > 180) return setErr("Longitude must be between -180 and 180.");
    if (!(radius > 0)) return setErr("Service radius must be more than 0 km.");
    if (!(cap_kg > 0)) return setErr("Capacity must be more than 0 kg.");
    if (f.open_days.length === 0) return setErr("Select at least one open day.");

    setBusy(true);
    try {
      // POST creates the profile the first time, PATCH edits it afterwards.
      await saveProfile(
        {
          business_name: f.business_name.trim(),
          latitude: lat,
          longitude: lon,
          radius_km: radius,
          capacity_kg: cap_kg,
          open_days: f.open_days,
        },
        !!dealer
      );
      // Rates: one category per call, only the boxes you filled in.
      for (const [category, v] of Object.entries(rates)) {
        if (v === "" || v === undefined) continue;
        const n = Number(v);
        if (!(n > 0)) throw new Error(`Rate for ${cap(category)} must be more than 0.`);
        const res = await saveRate(category, n);
        if (Array.isArray(res?.rates)) setSaved(res.rates);
      }
      setRates({});
      await refresh();
      setOk("Saved.");
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setBusy(false);
    }
  }

  if (!cats) return <Loading />;

  return (
    <form className="card" onSubmit={submit}>
      <h2>Dealer profile &amp; rates</h2>
      <ErrorMessage msg={err} />
      {ok && <div className="success">{ok}</div>}

      <label>Business name</label>
      <input value={f.business_name} onChange={set("business_name")} />
      <div className="grid">
        <div>
          <label>Latitude</label>
          <input type="text" inputMode="decimal" value={f.latitude} onChange={set("latitude")} />
        </div>
        <div>
          <label>Longitude</label>
          <input type="text" inputMode="decimal" value={f.longitude} onChange={set("longitude")} />
        </div>
        <div>
          <label>Service radius (km)</label>
          <input type="number" min="1" value={f.radius_km} onChange={set("radius_km")} />
        </div>
        <div>
          <label>Capacity (kg)</label>
          <input type="number" min="1" value={f.capacity_kg} onChange={set("capacity_kg")} />
        </div>
      </div>

      <label>Open days</label>
      <div className="row">
        {DAYS.map((d, i) => (
          <label key={d} style={{ margin: 0 }}>
            <input type="checkbox" checked={f.open_days.includes(i)} onChange={() => toggleDay(i)} /> {d}
          </label>
        ))}
      </div>

      <label>Rates (₹ per kg) — leave blank to keep unchanged</label>
      <div className="grid">
        {cats.map((c) => (
          <div key={c.category_id}>
            <small>{cap(c.name)}{c.verified_only ? " (verified only)" : ""}</small>
            <input
              type="number"
              min="0"
              step="0.01"
              value={rates[c.name] ?? ""}
              onChange={(e) => setRates({ ...rates, [c.name]: e.target.value })}
            />
          </div>
        ))}
      </div>

      {saved.length > 0 && (
        <p className="muted">
          Saved rates:{" "}
          {saved.map((x) => `${cap(x.category ?? x.category_name ?? "")} ${rupee(x.rate_per_kg ?? x.rate)}`).join(" · ")}
        </p>
      )}

      <div style={{ marginTop: 16 }}>
        <button disabled={busy}>{busy ? "Saving..." : dealer ? "Save changes" : "Create profile"}</button>
      </div>
    </form>
  );
}