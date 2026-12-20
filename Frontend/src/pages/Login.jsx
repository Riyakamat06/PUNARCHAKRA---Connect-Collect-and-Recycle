import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import ErrorMessage from "../components/ErrorMessage";
import { ROLE_HOME } from "../utils";

const FEATURES = [
  ["📍", "Smart dealer matching", "Ranked by price, distance, availability and reliability."],
  ["🤝", "Negotiate in one place", "Counter-offers and chat on every pickup request."],
  ["✅", "Transparent pickups", "Live status timeline, weight checks and recorded payments."],
];

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  if (user && ROLE_HOME[user.role]) return <Navigate to={ROLE_HOME[user.role]} replace />;

  async function submit(e) {
    e.preventDefault();
    setErr("");
    if (!email.trim() || !password) return setErr("Enter your email and password.");
    setBusy(true);
    try {
      const u = await login(email.trim(), password);
      navigate(ROLE_HOME[u.role] || "/", { replace: true });
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <section className="auth-hero">
        <div className="auth-hero-in">
          <span className="pill">♻ Circular economy, simplified</span>
          <h1>Turn your scrap into value.</h1>
          <p className="lead">
            PickWise connects scrap sellers with trusted dealers and coordinates the pickup from first offer to final payment.
          </p>
          <ul className="features">
            {FEATURES.map(([icon, title, text]) => (
              <li key={title}>
                <span className="ficon" aria-hidden="true">{icon}</span>
                <div><strong>{title}</strong><span>{text}</span></div>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <form className="authcard" onSubmit={submit}>
        <h2>Welcome back</h2>
        <p className="muted">Log in to continue to PickWise.</p>
        <ErrorMessage msg={err} />
        <label>Email</label>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <label>Password</label>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        <button disabled={busy}>{busy ? "Logging in..." : "Login"}</button>
        <p className="muted">
          New here? <Link to="/register">Create an account</Link>
        </p>
      </form>
    </div>
  );
}