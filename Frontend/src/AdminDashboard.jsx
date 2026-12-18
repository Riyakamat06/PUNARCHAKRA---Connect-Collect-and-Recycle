
import { useState } from 'react';
import './AdminDashboard.css';

function AdminDashboard({ onLogout }) {
  const [activeTab, setActiveTab] = useState('Overview');

  const [dealers, setDealers] = useState([
    {
      id: 1,
      name: 'Green Earth Recyclers',
      location: 'Vidyanagar, Hubli',
      materials: 'Metal, Plastic',
      status: 'Pending'
    },
    {
      id: 2,
      name: 'EcoLoop Recycling Centre',
      location: 'Keshwapur, Hubli',
      materials: 'Wood, Glass',
      status: 'Pending'
    },
    {
      id: 3,
      name: 'Smart Scrap Solutions',
      location: 'Gokul Road, Hubli',
      materials: 'E-Waste, Metal',
      status: 'Verified'
    }
  ]);

  const [categories, setCategories] = useState([
    'Metal',
    'Wood',
    'E-Waste',
    'Glass',
    'Plastic'
  ]);

  const [newCategory, setNewCategory] = useState('');

  const [mismatches] = useState([
    {
      id: 1,
      seller: 'Seller #101',
      dealer: 'Green Earth Recyclers',
      listedWeight: '25 kg',
      confirmedWeight: '32 kg',
      status: 'Under Review'
    }
  ]);

  const handleDealerStatus = (id, status) => {
    setDealers((previous) =>
      previous.map((dealer) =>
        dealer.id === id ? { ...dealer, status } : dealer
      )
    );
  };

  const addCategory = (e) => {
    e.preventDefault();

    const trimmedCategory = newCategory.trim();

    if (
      trimmedCategory &&
      !categories.some(
        (category) =>
          category.toLowerCase() === trimmedCategory.toLowerCase()
      )
    ) {
      setCategories((previous) => [...previous, trimmedCategory]);
      setNewCategory('');
    }
  };

  const removeCategory = (categoryToRemove) => {
    setCategories((previous) =>
      previous.filter((category) => category !== categoryToRemove)
    );
  };

  const menuItems = [
    'Overview',
    'Dealer Verification',
    'Manage Categories',
    'Weight Mismatch'
  ];

  return (
    <div className="admin-dashboard">
      <aside className="admin-sidebar">
        <div className="admin-logo">
          <span>♻</span>
          <h2>Punarchakra</h2>
        </div>

        <p className="admin-label">ADMIN PANEL</p>

        <nav className="admin-navigation">
          {menuItems.map((item) => (
            <button
              key={item}
              className={`admin-menu-item ${
                activeTab === item ? 'active' : ''
              }`}
              onClick={() => setActiveTab(item)}
            >
              {item}
            </button>
          ))}
        </nav>

        <button className="admin-logout" onClick={onLogout}>
          ↪ Logout
        </button>
      </aside>

      <main className="admin-main">
        <header className="admin-header">
          <div>
            <p>Administration</p>
            <h1>{activeTab}</h1>
          </div>
          <div className="admin-profile">
            <span>👤</span>
            <div>
              <strong>Administrator</strong>
              <small>Admin</small>
            </div>
          </div>
        </header>

        {activeTab === 'Overview' && (
          <>
            <section className="admin-welcome">
              <h2>Welcome to the Admin Dashboard!</h2>
              <p>
                Manage dealer verification, recycling categories and
                reported weight differences.
              </p>
            </section>

            <section className="admin-stats">
              <div className="admin-stat-card">
                <span>Total Dealers</span>
                <h2>{dealers.length}</h2>
              </div>

              <div className="admin-stat-card">
                <span>Verified Dealers</span>
                <h2>
                  {dealers.filter((dealer) => dealer.status === 'Verified').length}
                </h2>
              </div>

              <div className="admin-stat-card">
                <span>Pending Verification</span>
                <h2>
                  {dealers.filter((dealer) => dealer.status === 'Pending').length}
                </h2>
              </div>

              <div className="admin-stat-card">
                <span>Scrap Categories</span>
                <h2>{categories.length}</h2>
              </div>
            </section>

            <section className="admin-content-card">
              <h3>Recent Dealer Applications</h3>

              {dealers.slice(0, 3).map((dealer) => (
                <div className="admin-list-row" key={dealer.id}>
                  <div>
                    <strong>{dealer.name}</strong>
                    <p>{dealer.location}</p>
                  </div>
                  <span className={`admin-status ${dealer.status.toLowerCase()}`}>
                    {dealer.status}
                  </span>
                </div>
              ))}
            </section>
          </>
        )}

        {activeTab === 'Dealer Verification' && (
          <section className="admin-content-card">
            <h3>Dealer Verification Requests</h3>
            <p className="admin-description">
              Review dealer applications and update their verification status.
            </p>

            {dealers.map((dealer) => (
              <div className="admin-dealer-card" key={dealer.id}>
                <div className="admin-dealer-info">
                  <h3>{dealer.name}</h3>
                  <p>📍 {dealer.location}</p>
                  <p>Materials: {dealer.materials}</p>
                  <span className={`admin-status ${dealer.status.toLowerCase()}`}>
                    {dealer.status}
                  </span>
                </div>

                <div className="admin-actions">
                  {dealer.status !== 'Verified' && (
                    <button
                      className="admin-approve"
                      onClick={() => handleDealerStatus(dealer.id, 'Verified')}
                    >
                      Verify
                    </button>
                  )}

                  {dealer.status !== 'Rejected' && (
                    <button
                      className="admin-reject"
                      onClick={() => handleDealerStatus(dealer.id, 'Rejected')}
                    >
                      Reject
                    </button>
                  )}
                </div>
              </div>
            ))}
          </section>
        )}

        {activeTab === 'Manage Categories' && (
          <section className="admin-content-card">
            <h3>Scrap Material Categories</h3>
            <p className="admin-description">
              Add or remove material categories available on the platform.
            </p>

            <form className="admin-category-form" onSubmit={addCategory}>
              <input
                type="text"
                placeholder="Enter new category"
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
              />
              <button type="submit">Add Category</button>
            </form>

            <div className="admin-category-list">
              {categories.map((category) => (
                <div className="admin-category-item" key={category}>
                  <span>{category}</span>
                  <button onClick={() => removeCategory(category)}>
                    Remove
                  </button>
                </div>
              ))}
            </div>
          </section>
        )}

        {activeTab === 'Weight Mismatch' && (
          <section className="admin-content-card">
            <h3>Weight Difference Reports</h3>
            <p className="admin-description">
              Review differences between seller-estimated and dealer-confirmed
              scrap weights.
            </p>

            {mismatches.map((item) => (
              <div className="admin-mismatch-card" key={item.id}>
                <h3>Report #{item.id}</h3>
                <p>Seller: {item.seller}</p>
                <p>Dealer: {item.dealer}</p>
                <p>Seller Listed Weight: {item.listedWeight}</p>
                <p>Dealer Confirmed Weight: {item.confirmedWeight}</p>
                <span className="admin-status pending">{item.status}</span>
              </div>
            ))}
          </section>
        )}

        <footer className="admin-footer">
          Punarchakra © 2026 | Admin Dashboard
        </footer>
      </main>
    </div>
  );
}

export default AdminDashboard;
