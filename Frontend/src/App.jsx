import { useState } from 'react';
import Auth from './Auth';
import SellerDashboard from './SellerDashboard';
import DealerDashboard from './DealerDashboard';
import AdminDashboard from './AdminDashboard';
import './App.css';

// The backend returns roles as SELLER, DEALER or ADMIN.
// The screens below compare against Seller, Dealer and Admin,
// so we convert the role once, here, before it is stored.
const normalizeRole = (role) => {
  if (!role || typeof role !== 'string') return role;
  return role.charAt(0).toUpperCase() + role.slice(1).toLowerCase();
};

function App() {
  const [currentUser, setCurrentUser] = useState(null);

  const handleLogin = (user) => {
    setCurrentUser({
      ...user,
      role: normalizeRole(user?.role)
    });
  };

  const handleLogout = () => {
    setCurrentUser(null);
  };

  // Seller Dashboard
  if (currentUser?.role === 'Seller') {
    return <SellerDashboard onLogout={handleLogout} />;
  }

  // Dealer Dashboard
  if (currentUser?.role === 'Dealer') {
    return <DealerDashboard onLogout={handleLogout} />;
  }

  // Admin Dashboard
  if (currentUser?.role === 'Admin') {
    return <AdminDashboard onLogout={handleLogout} />;
  }

  return (
    <div className="app">

      {/* Navigation */}
      <nav className="navbar">
        <div className="nav-logo">
          <span>♻</span>
          <h2>Punarchakra</h2>
        </div>

        <div className="nav-links">
          <a href="#home">Home</a>
          <a href="#categories">Categories</a>
          <a href="#how-it-works">How It Works</a>
        </div>

        <button
          className="nav-login-btn"
          onClick={() => setCurrentUser({ role: 'Login' })}
        >
          Login / Register
        </button>
      </nav>

      {/* Hero Section */}
      <section className="hero-section" id="home">
        <div className="hero-content">
          <p className="hero-tagline">
            RECYCLE TODAY, PROTECT TOMORROW
          </p>

          <h1>
            Give Your Scrap a <span>Second Life</span>
          </h1>

          <p>
            Punarchakra connects scrap sellers with trusted recycling
            dealers. Turn your unused materials into valuable resources
            and help build a cleaner environment.
          </p>

          <button
            className="hero-btn"
            onClick={() => setCurrentUser({ role: 'Login' })}
          >
            Get Started
          </button>
        </div>

        <div className="hero-image">
          <div className="hero-image-content">
            <span>♻</span>
            <h2>Reduce. Reuse. Recycle.</h2>
            <p>Small actions create a greener future.</p>
          </div>
        </div>
      </section>

      {/* Impact Section */}
      <section className="impact-section">
        <div>
          <h2>♻</h2>
          <h3>Reduce Waste</h3>
          <p>Give reusable materials a new purpose.</p>
        </div>

        <div>
          <h2>🌱</h2>
          <h3>Protect Nature</h3>
          <p>Support responsible recycling practices.</p>
        </div>

        <div>
          <h2>🤝</h2>
          <h3>Connect People</h3>
          <p>Bring sellers and recycling dealers together.</p>
        </div>
      </section>

      {/* Categories Section */}
      <section className="categories-section" id="categories">
        <div className="section-heading">
          <p>WHAT WE COLLECT</p>
          <h2>Explore Scrap Categories</h2>
          <span>
            Find the right recycling solution for different materials.
          </span>
        </div>

        <div className="category-grid">
          <div className="category-card">
            <span>🔩</span>
            <h3>Metal</h3>
            <p>Recycle iron, aluminium and other metal scraps.</p>
          </div>

          <div className="category-card">
            <span>🪵</span>
            <h3>Wood</h3>
            <p>Give reusable wooden materials another purpose.</p>
          </div>

          <div className="category-card">
            <span>💻</span>
            <h3>E-Waste</h3>
            <p>Dispose of electronic waste responsibly.</p>
          </div>

          <div className="category-card">
            <span>🍾</span>
            <h3>Glass</h3>
            <p>Recycle glass bottles and other glass materials.</p>
          </div>

          <div className="category-card">
            <span>♻</span>
            <h3>Plastic</h3>
            <p>Help reduce plastic waste through recycling.</p>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="how-section" id="how-it-works">
        <div className="section-heading">
          <p>SIMPLE PROCESS</p>
          <h2>How Punarchakra Works</h2>
        </div>

        <div className="steps-grid">
          <div className="step-card">
            <span>01</span>
            <h3>List Your Scrap</h3>
            <p>
              Sellers add scrap details, material category, weight
              and pickup location.
            </p>
          </div>

          <div className="step-card">
            <span>02</span>
            <h3>Find Dealers</h3>
            <p>
              Discover suitable recycling dealers based on price,
              distance and trust.
            </p>
          </div>

          <div className="step-card">
            <span>03</span>
            <h3>Send Request</h3>
            <p>
              Connect with dealers and discuss the scrap collection
              request.
            </p>
          </div>

          <div className="step-card">
            <span>04</span>
            <h3>Recycle Responsibly</h3>
            <p>
              Complete the exchange and contribute towards a
              cleaner environment.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="footer">
        <div className="footer-logo">
          <span>♻</span>
          <h2>Punarchakra</h2>
        </div>

        <p>
          Connecting scrap sellers and recycling dealers for a
          sustainable tomorrow.
        </p>

        <p className="footer-copy">
          © 2026 Punarchakra. All rights reserved.
        </p>
      </footer>

      {/* Login and Registration Overlay */}
      {currentUser?.role === 'Login' && (
        <div className="auth-overlay">
          <button
            className="auth-close"
            onClick={() => setCurrentUser(null)}
          >
            ✕
          </button>

          <Auth onLogin={handleLogin} />
        </div>
      )}

    </div>
  );
}

export default App;