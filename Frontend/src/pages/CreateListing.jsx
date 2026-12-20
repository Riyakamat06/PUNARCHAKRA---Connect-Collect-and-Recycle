import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getCategories, uploadPhoto, createListing } from "../services/listingService";
import { fileUrl } from "../services/api";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { cap } from "../utils";

const today = () => new Date().toISOString().slice(0, 10);

export default function CreateListing() {
  const navigate = useNavigate();
  const [cats, setCats] = useState(null);
  const [f, setF] = useState({
    category: "", weight_kg: "", latitude: "", longitude: "", search_km: "10", preferred_date: today(), description: "",
  });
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

  async function onFiles(e) {
    const files = Array.from(e.target.files || []);
    e.target.value = "";
    setErr("");
    if (photos.length + files.length > 3) return setErr("You can add at most 3 photos.");
    for (const file of files) {
      if (!["image/jpeg", "image/png"].includes(file.type)) return setErr("Photos must be JPG or PNG.");
      if (file.size > 2 * 1024 * 1024) return setErr("Each photo must be 2 MB or smaller.");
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
    const weight = Number(f.weight_kg), lat = Number(f.latitude), lon = Number(f.longitude), km = Number(f.search_km);
    if (!f.category) return setErr("Choose a category.");
    if (!(weight > 0)) return setErr("Weight must be more than 0 kg.");
    if (f.latitude === "" || isNaN(lat) || lat < -90 || lat > 90) return setErr("Latitude must be between -90 and 90.");
    if (f.longitude === "" || isNaN(lon) || lon < -180 || lon > 180) return setErr("Longitude must be between -180 and 180.");
    if (!(km > 0)) return setErr("Search distance must be more than 0 km.");
    if (!f.preferred_date) return setErr("Choose a preferred pickup date.");
    if (photos.length < 1) return setErr("Add at least 1 photo.");

    setBusy(true);
    try {
      const res = await createListing({
        category: f.category,
        weight_kg: weight,
        latitude: lat,
        longitude: lon,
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
          <label>Weight (kg)</label>
          <input type="number" min="0" step="0.01" value={f.weight_kg} onChange={set("weight_kg")} />
        </div>
        <div>
          <label>Latitude</label>
          <input type="text" inputMode="decimal" value={f.latitude} onChange={set("latitude")} placeholder="e.g. 15.3647" />
        </div>
        <div>
          <label>Longitude</label>
          <input type="text" inputMode="decimal" value={f.longitude} onChange={set("longitude")} placeholder="e.g. 75.1240" />
        </div>
        <div>
          <label>Search distance (km)</label>
          <input type="number" min="1" value={f.search_km} onChange={set("search_km")} />
        </div>
        <div>
          <label>Preferred pickup date</label>
          <input type="date" min={today()} value={f.preferred_date} onChange={set("preferred_date")} />
        </div>
      </div>

      <label>Description (optional)</label>
      <textarea rows="2" value={f.description} onChange={set("description")} />

      <label>Photos (1 to 3, JPG/PNG, max 2 MB each)</label>
      <input type="file" accept="image/jpeg,image/png" multiple onChange={onFiles} disabled={uploading || photos.length >= 3} />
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