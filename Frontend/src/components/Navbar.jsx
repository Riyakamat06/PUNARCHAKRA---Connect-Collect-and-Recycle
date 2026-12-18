import './Navbar.css'

function Navbar({ user, onLogout, onHome }) {
  return (
    <nav className="main-navbar">
      <div className="navbar-brand" onClick={onHome}>
        <div className="navbar-logo">P</div>
        <div>
          <h2>Punarchakra</h2>
          <span>Connect • Collect • Recycle</span>
        </div>
      </div>

      <div className="navbar-right">
        {user && (
          <span className="navbar-user">
            Welcome, {user.name || user.email || 'User'}
          </span>
        )}

        {onHome && (
          <button className="navbar-home-btn" onClick={onHome}>
            Home
          </button>
        )}

        {onLogout && (
          <button className="navbar-logout-btn" onClick={onLogout}>
            Logout
          </button>
        )}
      </div>
    </nav>
  )
}

export default Navbar