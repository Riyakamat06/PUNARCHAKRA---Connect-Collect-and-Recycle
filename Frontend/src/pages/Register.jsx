import { useState } from "react";
import { Link } from "react-router-dom";
import { register } from "../services/authService";
import ErrorMessage from "../components/ErrorMessage";

export default function Register() {
  const [f, setF] = useState({ name: "", email: "", password: "", phone: "", role: "SELLER" });
  const [err, setErr] = useState("");
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setErr("");
    if (!f.name.trim() || !f.email.trim() || !f.password) return setErr("Name, email and password are required.");
    setBusy(true);
    try {
      const body = { name: f.name.trim(), email: f.email.trim(), password: f.password, role: f.role };
      if (f.phone.trim()) body.phone = f.phone.trim();
      await register(body);
      setDone(true);
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setBusy(false);
    }
  }

  if (done)
    return (
      <div className="card" style={{ maxWidth: 420, margin: "30px auto" }}>
        <div className="success">Account created.</div>
        <Link className="btn" to="/login">Go to login</Link>
      </div>
    );

  return (
    <form className="card" style={{ maxWidth: 420, margin: "30px auto" }} onSubmit={submit}>
      <h2>Create account</h2>
      <ErrorMessage msg={err} />
      <label>I am a</label>
      <select value={f.role} onChange={set("role")}>
        <option value="SELLER">Seller</option>
        <option value="DEALER">Dealer</option>
      </select>
      <label>Name</label>
      <input value={f.name} onChange={set("name")} />
      <label>Email</label>
      <input type="email" value={f.email} onChange={set("email")} />
      <label>Phone (optional)</label>
      <input value={f.phone} onChange={set("phone")} />
      <label>Password</label>
      <input type="password" value={f.password} onChange={set("password")} />
      <div style={{ marginTop: 14 }}>
        <button disabled={busy}>{busy ? "Creating..." : "Register"}</button>
      </div>
      <p className="muted">
        Already registered? <Link to="/login">Login</Link>
      </p>
    </form>
  );
}