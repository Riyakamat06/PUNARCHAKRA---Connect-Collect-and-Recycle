import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getCategories, uploadPhoto, createListing } from "../services/listingService";
import { fileUrl } from "../services/api";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { cap, LIMITS, isoDay } from "../utils";

// Approximate city centres, used when the seller does not want to share the device location.
const AREAS = [
  { name: "Hubballi", latitude: 15.3647, longitude: 75.124 },
  { name: "Dharwad", latitude: 15.4589, longitude: 75.0078 },
  { name: "Belagavi", latitude: 15.8497, longitude: 74.4977 },
  { name: "Bengaluru", latitude: 12.9716, longitude: 77.5946 },
];

export default function CreateListing() {
  const navigate = useNavigate();
  const today = isoDay(0);
  const lastDay = isoDay(LIMITS.DAYS_AHEAD);
  const [cats, setCats] = useState(null);
  const [f, setF] = useState({
    category: "", weight_kg: "", search_km: "10", preferred_date: today, description: "",
  });
  // The backend still needs latitude/longitude, but the seller never types them.
  const [loc, setLoc] = useState(null);
  const [locBusy, setLocBusy] = useState(false);
  const [photos, setPhotos] = useState([]); // uploaded paths
  const [uploading, setUploading] = useState(false);
  const [err, setErr] = useState("");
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

  function useMyLocation() {
    setErr("");
    if (!navigator.geolocation) return setErr("This browser cannot share your location. Choose your area instead.");
    setLocBusy(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLoc({ latitude: pos.coords.latitude, longitude: pos.coords.longitude, label: "Current location" });
        setLocBusy(false);
      },
      () => {
        setLocBusy(false);
        setErr("Could not get your location. Allow location access, or choose your area instead.");
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  }

  function chooseArea(e) {
    const a = AREAS.find((x) => x.name === e.target.value);
    if (a) setLoc({ latitude: a.latitude, longitude: a.longitude, label: a.name });
  }

  async function onFiles(e) {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    setErr("");
    if (files.length === 0) return;
    if (photos.length + files.length > LIMITS.MAX_PHOTOS)
      return setErr(`You can add 1 to ${LIMITS.MAX_PHOTOS} photos per listing.`);
    for (const file of files) {
      if (!["image/jpeg", "image/png"].includes(file.type))
        return setErr(`"${file.name}" is not allowed. Photos must be JPG or PNG.`);
      if (file.size > LIMITS.PHOTO_MB * 1024 * 1024)
        return setErr(`"${file.name}" is too large. Each photo must be ${LIMITS.PHOTO_MB} MB or smaller.`);
    }
    setUploading(true);
    try {
      const paths = [];
      for (const file of files) paths.push(await uploadPhoto(file));
      setPhotos((p) => [...p, ...paths]);
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setUploading(false);
    }
  }

  async function submit(e) {
    e.preventDefault();
    setErr("");
    const weight = Number(f.weight_kg), km = Number(f.search_km);
    if (!f.category) return setErr("Choose a category.");
    if (!(weight > 0)) return setErr("Weight must be more than 0 kg.");
    if (weight > LIMITS.MAX_WEIGHT) return setErr(`Weight cannot be more than ${LIMITS.MAX_WEIGHT.toLocaleString()} kg. Split the listing into smaller ones.`);
    if (!loc) return setErr("Set the pickup location: use your current location or choose your area.");
    if (!(km >= 1 && km <= LIMITS.MAX_KM)) return setErr(`Search distance must be between 1 and ${LIMITS.MAX_KM} km.`);
    if (f.preferred_date && (f.preferred_date < today || f.preferred_date > lastDay))
      return setErr(`Preferred date must be within the next ${LIMITS.DAYS_AHEAD} days.`);
    if (photos.length < 1) return setErr(`Add at least 1 photo (JPG or PNG, up to ${LIMITS.PHOTO_MB} MB).`);

    setBusy(true);
    try {
      const res = await createListing({
        category: f.category,
        weight_kg: weight,
        latitude: loc.latitude,
        longitude: loc.longitude,
        search_km: km,
        preferred_date: f.preferred_date,
        description: f.description.trim() || undefined,
        photos,
      });
      navigate(`/seller/listings/${res.listing.listing_id}/dealers`, { state: { warnings: res.warnings || [] } });
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setBusy(false);
    }
  }

  if (!cats) return <Loading />;

  return (
    <form className="card" onSubmit={submit}>
      <h2>Create listing</h2>
      <ErrorMessage msg={err} />

      <label>Category</label>
      <select value={f.category} onChange={set("category")}>
        <option value="">Select...</option>
        {cats.map((c) => (
          <option key={c.category_id} value={c.name}>{cap(c.name)}</option>
        ))}
      </select>

      <div className="grid">
        <div>
          <label>Weight (kg, up to {LIMITS.MAX_WEIGHT.toLocaleString()})</label>
          <input type="number" min="0" max={LIMITS.MAX_WEIGHT} step="0.01" value={f.weight_kg} onChange={set("weight_kg")} />
        </div>
        <div>
          <label>Search distance (km, 1 to {LIMITS.MAX_KM})</label>
          <input type="number" min="1" max={LIMITS.MAX_KM} value={f.search_km} onChange={set("search_km")} />
        </div>
        <div>
          <label>Preferred pickup date</label>
          <input type="date" min={today} max={lastDay} value={f.preferred_date} onChange={set("preferred_date")} />
        </div>
      </div>

      <label>Pickup location</label>
      <div className="row">
        <button type="button" className="secondary" disabled={locBusy} onClick={useMyLocation}>
          {locBusy ? "Getting location..." : "Use my current location"}
        </button>
        <span className="muted">or</span>
        <select style={{ maxWidth: 220 }} value="" onChange={chooseArea}>
          <option value="">Choose your area...</option>
          {AREAS.map((a) => (
            <option key={a.name} value={a.name}>{a.name}</option>
          ))}
        </select>
      </div>
      {loc ? <div className="success">Location set: {loc.label}</div> : <p className="muted">No location set yet.</p>}

      <label>Description (optional)</label>
      <textarea rows="2" value={f.description} onChange={set("description")} />

      <label>Photos (1 to {LIMITS.MAX_PHOTOS}, JPG or PNG, up to {LIMITS.PHOTO_MB} MB each)</label>
      <input
        type="file"
        accept="image/jpeg,image/png"
        multiple
        onChange={onFiles}
        disabled={uploading || photos.length >= LIMITS.MAX_PHOTOS}
      />
      {uploading && <Loading text="Uploading..." />}
      <div className="row" style={{ marginTop: 8 }}>
        {photos.map((p) => (
          <div key={p}>
            <img className="thumb" src={fileUrl(p)} alt="scrap" />
            <div>
              <button type="button" className="secondary" onClick={() => setPhotos(photos.filter((x) => x !== p))}>Remove</button>
            </div>
          </div>
        ))}
      </div>

      <div style={{ marginTop: 16 }}>
        <button disabled={busy || uploading}>{busy ? "Saving..." : "Create listing & find dealers"}</button>
      </div>
    </form>
  );
}