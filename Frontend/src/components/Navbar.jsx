import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const cls = ({ isActive }) => (isActive ? "active" : "");

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const out = () => {
    logout();
    navigate("/login");
  };

  return (
    <header className="nav">
      <div className="nav-inner">
        <Link to="/" className="brand">
          <span className="logo">♻</span>PickWise
        </Link>

        <nav className="nav-links">
          {user?.role === "SELLER" && (
            <>
              <NavLink end to="/seller" className={cls}>My listings</NavLink>
              <NavLink end to="/seller/new" className={cls}>New listing</NavLink>
              <NavLink end to="/seller/requests" className={cls}>My requests</NavLink>
              <NavLink end to="/orders" className={cls}>Orders</NavLink>
            </>
          )}
          {user?.role === "DEALER" && (
            <>
              <NavLink end to="/dealer" className={cls}>Inbox</NavLink>
              <NavLink end to="/orders" className={cls}>Orders</NavLink>
              <NavLink end to="/dealer/profile" className={cls}>Profile &amp; rates</NavLink>
            </>
          )}
          {user?.role === "ADMIN" && <NavLink end to="/admin" className={cls}>Reviews</NavLink>}
        </nav>

        <div className="nav-user">
          {user ? (
            <>
              <Link to="/profile">
                <span className="avatar">{(user.name || "?").charAt(0).toUpperCase()}</span>
                {user.name}
              </Link>
              <button className="secondary" onClick={out}>Logout</button>
            </>
          ) : (
            <>
              <Link to="/login">Login</Link>
              <Link className="btn" to="/register">Register</Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}