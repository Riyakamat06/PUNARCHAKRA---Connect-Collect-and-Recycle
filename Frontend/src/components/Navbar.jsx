import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function Navbar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const out = () => {
    logout();
    navigate("/login");
  };

  return (
    <nav className="nav">
      <Link to="/" className="brand">PickWise</Link>
      {user?.role === "SELLER" && (
        <>
          <Link to="/seller">My listings</Link>
          <Link to="/seller/new">New listing</Link>
          <Link to="/seller/requests">My requests</Link>
        </>
      )}
      {user?.role === "DEALER" && (
        <>
          <Link to="/dealer">Inbox</Link>
          <Link to="/dealer/profile">Profile &amp; rates</Link>
        </>
      )}
      {user?.role === "ADMIN" && <Link to="/admin">Reviews</Link>}
      {user ? (
        <>
          <span>{user.name}</span>
          <button className="secondary" onClick={out}>Logout</button>
        </>
      ) : (
        <>
          <Link to="/login">Login</Link>
          <Link to="/register">Register</Link>
        </>
      )}
    </nav>
  );
}