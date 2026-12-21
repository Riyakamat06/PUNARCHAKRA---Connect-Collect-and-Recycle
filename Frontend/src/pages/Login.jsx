import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import ErrorMessage from "../components/ErrorMessage";
import { ROLE_HOME } from "../utils";

const TYPES = [
  ["SELLER", "Seller"],
  ["DEALER", "Dealer"],
  ["ADMIN", "Admin"],
];

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [role, setRole] = useState("SELLER");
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
      const u = await login(email.trim(), password, role);
      navigate(ROLE_HOME[u.role] || "/", { replace: true });
    } catch (e2) {
      setErr(e2.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth">
      <aside className="auth-hero">
        <h1>PickWise</h1>
        <p>Connect and collect. Sell your scrap to the right dealer at a fair price.</p>
        <ul>
          <li><span>✓</span> Dealers ranked by price, distance and trust</li>
          <li><span>✓</span> Negotiate with counter-offers in chat</li>
          <li><span>✓</span> Verified weights and recorded payments</li>
        </ul>
      </aside>

      <form className="auth-form" onSubmit={submit}>
        <h2>Welcome back</h2>
        <p className="muted">Choose your account type and sign in.</p>
        <ErrorMessage msg={err} />

        <div className="seg">
          {TYPES.map(([value, text]) => (
            <button
              type="button"
              key={value}
              className={role === value ? "active" : ""}
              onClick={() => setRole(value)}
            >
              {text}
            </button>
          ))}
        </div>

        <label>Email</label>
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
        <label>Password</label>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />

        <button className="full" disabled={busy}>
          {busy ? "Signing in..." : `Sign in as ${TYPES.find((t) => t[0] === role)[1]}`}
        </button>
        <p className="muted" style={{ textAlign: "center" }}>
          New here? <Link to="/register">Create an account</Link>
        </p>
      </form>
    </div>
  );
}