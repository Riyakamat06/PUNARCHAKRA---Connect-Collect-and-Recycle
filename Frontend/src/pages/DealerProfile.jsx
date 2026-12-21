import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { getCategories } from "../services/listingService";
import { saveProfile, saveRate } from "../services/dealerService";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { DAYS, cap, rupee } from "../utils";

// Approximate city centres, used when the dealer does not want to share the device location.
const AREAS = [
  { name: "Hubballi", latitude: 15.3647, longitude: 75.124 },
  { name: "Dharwad", latitude: 15.4589, longitude: 75.0078 },
  { name: "Belagavi", latitude: 15.8497, longitude: 74.4977 },
  { name: "Bengaluru", latitude: 12.9716, longitude: 77.5946 },
];

export default function DealerProfile() {
  const { dealer, refresh } = useAuth();
  const [cats, setCats] = useState(null);
  const [f, setF] = useState({
    business_name: dealer?.business_name ?? "",
    latitude: dealer?.latitude ?? "",
    longitude: dealer?.longitude ?? "",
    service_radius_km: dealer?.service_radius_km ?? "10",
    capacity_kg: dealer?.capacity_kg ?? "",
    open_days: dealer?.open_days ?? [0, 1, 2, 3, 4],
  });
  const [rates, setRates] = useState({}); // values typed in the boxes
  const [saved, setSaved] = useState([]); // rates returned by the backend
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const [locText, setLocText] = useState(dealer?.latitude != null ? "Saved location" : "");

  const setPlace = (latitude, longitude, text) => {
    setF((old) => ({ ...old, latitude, longitude }));
    setLocText(text);
  };

  function useMyLocation() {
    setErr("");
    if (!navigator.geolocation) return setErr("This browser cannot share your location. Choose your area instead.");
    navigator.geolocation.getCurrentPosition(
      (pos) => setPlace(pos.coords.latitude, pos.coords.longitude, "Current location"),
      () => setErr("Could not get your location. Allow location access, or choose your area instead."),
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }

  function chooseArea(e) {
    const a = AREAS.find((x) => x.name === e.target.value);
    if (a) setPlace(a.latitude, a.longitude, a.name);
  }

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
    const lat = Number(f.latitude), lon = Number(f.longitude), radius = Number(f.service_radius_km), cap_kg = Number(f.capacity_kg);
    if (!f.business_name.trim()) return setErr("Business name is required.");
    if (f.latitude === "" || f.longitude === "") return setErr("Set your shop location: use your current location or choose your area.");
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
          service_radius_km: radius,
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
      <label>Shop location</label>
      <div className="row">
        <button type="button" className="secondary" onClick={useMyLocation}>Use my current location</button>
        <span className="muted">or</span>
        <select style={{ maxWidth: 220 }} value="" onChange={chooseArea}>
          <option value="">Choose your area...</option>
          {AREAS.map((x) => (
            <option key={x.name} value={x.name}>{x.name}</option>
          ))}
        </select>
      </div>
      {locText ? <div className="success">Location set: {locText}</div> : <p className="muted">No location set yet.</p>}

      <div className="grid">
        <div>
          <label>Service radius (km)</label>
          <input type="number" min="1" value={f.service_radius_km} onChange={set("service_radius_km")} />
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