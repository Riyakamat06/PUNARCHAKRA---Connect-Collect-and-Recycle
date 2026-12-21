import { useEffect, useState } from "react";
import { mySummary } from "../services/authService";
import { useAuth } from "../context/AuthContext";
import Loading from "../components/Loading";
import ErrorMessage from "../components/ErrorMessage";
import { label, fmtDate } from "../utils";

// Flatten whatever /me/summary returns into number tiles and plain detail rows.
function collect(obj, prefix, tiles, rows, depth = 0) {
  Object.entries(obj || {}).forEach(([k, v]) => {
    if (k === "success" || v === null || v === undefined) return;
    const name = prefix ? `${prefix} · ${label(k)}` : label(k);
    if (typeof v === "number") tiles.push([name, v]);
    else if (Array.isArray(v)) {
      if (v.length && v.every((x) => typeof x !== "object")) rows.push([name, v.join(", ")]);
      else tiles.push([name, v.length]);
    } else if (typeof v === "object") {
      if (depth < 2) collect(v, name, tiles, rows, depth + 1);
    } else rows.push([name, /_at$|date/i.test(k) ? fmtDate(v) : String(v)]);
  });
}

export default function Profile() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    mySummary().then(setData).catch((e) => setErr(e.message));
  }, []);

  const tiles = [];
  const rows = [];
  if (data) collect(data.summary ?? data, "", tiles, rows);

  return (
    <>
      <div className="profile-head">
        <div className="avatar big">{(user.name || "?").charAt(0).toUpperCase()}</div>
        <div>
          <h2>{user.name}</h2>
          <div className="sub">
            {user.email}
            {user.phone ? ` · ${user.phone}` : ""}
          </div>
        </div>
        <span className="badge light">{label(user.role)}</span>
      </div>

      <h3>Your activity</h3>
      <ErrorMessage msg={err} />
      {!data && !err && <Loading />}

      {data && tiles.length > 0 && (
        <div className="stats">
          {tiles.map(([name, value]) => (
            <div className="stat" key={name}>
              <div className="num">{value}</div>
              <div className="lbl">{name}</div>
            </div>
          ))}
        </div>
      )}

      {data && rows.length > 0 && (
        <div className="card">
          <dl className="kv">
            {rows.map(([name, value]) => (
              <div key={name} style={{ display: "contents" }}>
                <dt>{name}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {data && tiles.length === 0 && rows.length === 0 && <p className="muted">No summary data yet.</p>}
    </>
  );
}