
import { useState } from 'react'
import ScrapListing from './ScrapListing'
import './SellerDashboard.css'

function SellerDashboard({ onLogout }) {
  const [activeTab, setActiveTab] = useState('Overview')
  const [showListingForm, setShowListingForm] = useState(false)
  const [listings, setListings] = useState([])
  const [requests, setRequests] = useState([])
  const [selectedListingId, setSelectedListingId] = useState('')

  const menuItems = [
    { name: 'Overview', icon: '◫' },
    { name: 'My Scrap Listings', icon: '▤' },
    { name: 'Find Dealers', icon: '⌕' },
    { name: 'My Requests', icon: '⇄' },
    { name: 'My Profile', icon: '♙' }
  ]

  // Demonstration dealer data. Not connected to the backend.
  const dealers = [
    {
      id: 1,
      name: 'Green Earth Recyclers',
      initials: 'GE',
      location: 'Vidyanagar, Hubli',
      distance: '2.4 km',
      rating: '4.9',
      materials: ['Metal', 'Plastic', 'Glass'],
      price: '₹32/kg',
      tag: 'Best Price',
      verified: true
    },
    {
      id: 2,
      name: 'EcoLoop Recycling Centre',
      initials: 'ER',
      location: 'Keshwapur, Hubli',
      distance: '1.8 km',
      rating: '4.8',
      materials: ['Metal', 'Wood', 'Plastic'],
      price: '₹29/kg',
      tag: 'Nearest',
      verified: true
    },
    {
      id: 3,
      name: 'Smart Scrap Solutions',
      initials: 'SS',
      location: 'Gokul Road, Hubli',
      distance: '4.2 km',
      rating: '4.7',
      materials: ['E-Waste', 'Metal', 'Glass'],
      price: '₹35/kg',
      tag: 'Trusted Dealer',
      verified: true
    }
  ]

  const handleListingSubmit = (listing) => {
    const newListing = {
      ...listing,
      id: Date.now(),
      date: new Date().toLocaleDateString(),
      status: 'Pending'
    }

    setListings((previous) => [...previous, newListing])
    setSelectedListingId(String(newListing.id))
    setShowListingForm(false)
    setActiveTab('My Scrap Listings')
  }

  const handleSendRequest = (dealer) => {
    if (listings.length === 0) {
      alert('Please create a scrap listing before sending a dealer request.')
      setShowListingForm(true)
      return
    }

    const selectedListing = listings.find(
      (listing) => String(listing.id) === String(selectedListingId)
    )

    if (!selectedListing) {
      alert('Please select a scrap listing first.')
      return
    }

    if (!dealer.materials.includes(selectedListing.material)) {
      alert(`${dealer.name} does not accept ${selectedListing.material}.`)
      return
    }

    if (selectedListing.material === 'E-Waste' && !dealer.verified) {
      alert('E-Waste can only be matched with verified dealers.')
      return
    }

    const alreadyRequested = requests.some(
      (request) =>
        request.dealerId === dealer.id &&
        request.listingId === selectedListing.id
    )

    if (alreadyRequested) {
      alert('You have already sent a request to this dealer for this listing.')
      setActiveTab('My Requests')
      return
    }

    const newRequest = {
      id: `REQ-${Date.now().toString().slice(-6)}`,
      dealerId: dealer.id,
      dealerName: dealer.name,
      dealerLocation: dealer.location,
      material: selectedListing.material,
      weight: selectedListing.weight,
      listingId: selectedListing.id,
      price: dealer.price,
      date: new Date().toLocaleDateString(),
      status: 'Pending'
    }

    setRequests((previous) => [newRequest, ...previous])
    setActiveTab('My Requests')
  }

  const isDealerCompatible = (dealer) => {
    const selectedListing = listings.find(
      (listing) => String(listing.id) === String(selectedListingId)
    )

    if (!selectedListing) return false

    return (
      dealer.materials.includes(selectedListing.material) &&
      (selectedListing.material !== 'E-Waste' || dealer.verified)
    )
  }

  return (
    <div className="seller-dashboard">
      <aside className="seller-sidebar">
        <div className="seller-logo">
          <span>♻</span>
          <div>
            PUNARCHAKRA
            <small>RECYCLE SMARTER</small>
          </div>
        </div>

        <p className="sidebar-label">WORKSPACE</p>

        <nav className="seller-navigation">
          {menuItems.map((item) => (
            <button
              key={item.name}
              className={`sidebar-item ${activeTab === item.name ? 'active' : ''}`}
              onClick={() => {
                setActiveTab(item.name)
                setShowListingForm(false)
              }}
            >
              <span className="menu-icon">{item.icon}</span>
              {item.name}

              {item.name === 'My Requests' && requests.length > 0 && (
                <span className="request-menu-count">{requests.length}</span>
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-help">
            <span>🌱</span>
            <strong>Recycle for a better tomorrow.</strong>
            <small>Every small action matters.</small>
          </div>

          <button className="seller-logout" onClick={onLogout}>
            ↪ Sign out
          </button>
        </div>
      </aside>

      <main className="seller-main">
        <header className="seller-header">
          <div>
            <span className="dashboard-eyebrow">SELLER WORKSPACE</span>
            <h1>{showListingForm ? 'Create a listing' : activeTab}</h1>
            <p>Manage your recyclable materials and dealer connections.</p>
          </div>

          <div className="seller-user">
            <div className="user-avatar">S</div>
            <div>
              <strong>Seller Account</strong>
              <small>Member</small>
            </div>
          </div>
        </header>

        {showListingForm && (
          <ScrapListing
            onCancel={() => setShowListingForm(false)}
            onSubmit={handleListingSubmit}
          />
        )}

        {!showListingForm && activeTab === 'Overview' && (
          <>
            <section className="seller-welcome">
              <div>
                <span>YOUR RECYCLING JOURNEY STARTS HERE</span>
                <h2>Turn your scrap<br />into something valuable.</h2>
                <p>
                  List your recyclable materials and connect with
                  suitable dealers through Punarchakra.
                </p>
                <button onClick={() => setShowListingForm(true)}>
                  + Create New Listing
                </button>
              </div>
              <div className="seller-welcome-icon">♻</div>
            </section>

            <div className="dashboard-section-heading">
              <div>
                <h2>Your activity</h2>
                <p>A quick overview of your recycling account.</p>
              </div>
            </div>

            <section className="seller-stats">
              <div className="seller-stat-card">
                <div className="stat-icon">▤</div>
                <p>Total Listings</p>
                <h2>{listings.length}</h2>
                <small>Materials listed by you</small>
              </div>

              <div className="seller-stat-card">
                <div className="stat-icon">⌕</div>
                <p>Dealer Matches</p>
                <h2>{dealers.length}</h2>
                <small>Sample dealer profiles</small>
              </div>

              <div className="seller-stat-card">
                <div className="stat-icon">⇄</div>
                <p>Active Requests</p>
                <h2>{requests.filter((request) => request.status === 'Pending').length}</h2>
                <small>Requests awaiting response</small>
              </div>
            </section>

            <section className="seller-activity">
              <div className="activity-heading">
                <div>
                  <h2>Recent activity</h2>
                  <p>Your latest listing updates.</p>
                </div>
                <button onClick={() => setActiveTab('My Scrap Listings')}>
                  View all →
                </button>
              </div>

              {listings.length === 0 ? (
                <div className="seller-empty">
                  <span>📋</span>
                  <h3>No activity yet</h3>
                  <p>Your newly created scrap listings will appear here.</p>
                  <button onClick={() => setShowListingForm(true)}>
                    Create your first listing
                  </button>
                </div>
              ) : (
                listings.slice(-3).reverse().map((listing) => (
                  <div className="activity-item" key={listing.id}>
                    <span className="activity-icon">♻</span>
                    <div>
                      <strong>{listing.material} listing created</strong>
                      <small>{listing.date}</small>
                    </div>
                    <span className="status-pending">{listing.status}</span>
                  </div>
                ))
              )}
            </section>
          </>
        )}

        {!showListingForm && activeTab === 'My Scrap Listings' && (
          <section className="seller-activity">
            <div className="activity-heading">
              <div>
                <h2>My Scrap Listings</h2>
                <p>View and manage your submitted materials.</p>
              </div>
              <button onClick={() => setShowListingForm(true)}>
                + Add New Listing
              </button>
            </div>

            {listings.length === 0 ? (
              <div className="seller-empty">
                <span>📦</span>
                <h3>No scrap listings yet</h3>
                <p>Your submitted materials will be displayed here.</p>
                <button onClick={() => setShowListingForm(true)}>
                  Create Listing →
                </button>
              </div>
            ) : (
              <div className="listing-results">
                {listings.map((listing) => (
                  <div className="listing-result-card" key={listing.id}>
                    <h3>{listing.material}</h3>
                    <p>Estimated Weight: {listing.weight} kg</p>
                    <p>Location: {listing.location}</p>
                    <p>Photos: {listing.photos?.length || 0}</p>
                    <p>Date: {listing.date}</p>
                    <span>{listing.status}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}

        {!showListingForm && activeTab === 'Find Dealers' && (
          <section className="seller-dealers-page">
            <div className="dealer-search-heading">
              <div>
                <span>SMART DEALER MATCHING</span>
                <h2>Discover trusted recycling partners.</h2>
                <p>Explore sample dealer profiles and their material rates.</p>
              </div>
              <div className="dealer-total">
                <strong>03</strong>
                <small>Sample dealers</small>
              </div>
            </div>

            <div className="dealer-ranking-info">
              <div>🏆 <strong>Best Price</strong><small>Competitive rates</small></div>
              <div>📍 <strong>Nearest</strong><small>Closer to your area</small></div>
              <div>✓ <strong>Trusted</strong><small>Verified profile</small></div>
            </div>

            <div className="dealer-listing-selector">
              <label htmlFor="dealer-listing-select">
                Select the scrap listing you want to match
              </label>

              <select
                id="dealer-listing-select"
                value={selectedListingId}
                onChange={(e) => setSelectedListingId(e.target.value)}
              >
                <option value="">Choose a scrap listing</option>

                {listings.map((listing) => (
                  <option key={listing.id} value={listing.id}>
                    {listing.material} - {listing.weight} kg
                  </option>
                ))}
              </select>

              {listings.length === 0 && (
                <p>Create a scrap listing before contacting dealers.</p>
              )}
            </div>

            <div className="seller-dealer-grid">
              {dealers.map((dealer) => {
                const compatible = isDealerCompatible(dealer)

                return (
                  <article className="seller-dealer-card" key={dealer.id}>
                    <div className="seller-dealer-top">
                      <div className="seller-dealer-avatar">
                        {dealer.initials}
                      </div>
                      <span className="seller-dealer-tag">{dealer.tag}</span>
                    </div>

                    <h3>{dealer.name}</h3>

                    <div className="seller-dealer-verification">
                      {dealer.verified ? '✓ Verified dealer' : 'Verification pending'}
                    </div>

                    <p className="seller-dealer-location">
                      📍 {dealer.location} · {dealer.distance}
                    </p>

                    <div className="seller-dealer-rating">
                      ⭐ {dealer.rating} <small>Sample rating</small>
                    </div>

                    <div className="seller-dealer-materials">
                      <span>Accepted materials</span>
                      <div>
                        {dealer.materials.map((material) => (
                          <small key={material}>{material}</small>
                        ))}
                      </div>
                    </div>

                    <div className="seller-dealer-price">
                      <div>
                        <small>Illustrative rate</small>
                        <strong>{dealer.price}</strong>
                      </div>

                      <button
                        onClick={() => handleSendRequest(dealer)}
                        disabled={!compatible}
                        title={!compatible ? 'Select a compatible scrap listing first' : ''}
                      >
                        Send Request →
                      </button>
                    </div>

                    {!compatible && (
                      <p className="dealer-compatibility-note">
                        Select a compatible listing to send a request.
                      </p>
                    )}
                  </article>
                )
              })}
            </div>

            <p className="dealer-demo-note">
              Note: Dealer names, prices, distances and ratings shown here
              are demonstration data, not live offers.
            </p>
          </section>
        )}

        {!showListingForm && activeTab === 'My Requests' && (
          <section className="seller-activity seller-requests-page">
            <div className="activity-heading">
              <div>
                <h2>My Dealer Requests</h2>
                <p>Track the requests you have sent to recycling dealers.</p>
              </div>
              <span className="requests-total">
                {requests.length} {requests.length === 1 ? 'Request' : 'Requests'}
              </span>
            </div>

            {requests.length === 0 ? (
              <div className="seller-empty">
                <span>🤝</span>
                <h3>No dealer requests yet</h3>
                <p>
                  Create a scrap listing and find a suitable dealer
                  to send your first request.
                </p>
                <button onClick={() => setActiveTab('Find Dealers')}>
                  Explore Dealers →
                </button>
              </div>
            ) : (
              <div className="seller-request-list">
                {requests.map((request) => (
                  <article className="seller-request-card" key={request.id}>
                    <div className="request-card-top">
                      <div className="request-material-icon">♻</div>
                      <div className="request-card-title">
                        <span>{request.id}</span>
                        <h3>{request.material} Request</h3>
                      </div>
                      <span className={`request-status ${request.status.toLowerCase().replace(' ', '-')}`}>
                        {request.status}
                      </span>
                    </div>

                    <div className="request-details-grid">
                      <div>
                        <small>Dealer</small>
                        <strong>{request.dealerName}</strong>
                      </div>
                      <div>
                        <small>Estimated weight</small>
                        <strong>{request.weight} kg</strong>
                      </div>
                      <div>
                        <small>Illustrative rate</small>
                        <strong>{request.price}</strong>
                      </div>
                      <div>
                        <small>Request date</small>
                        <strong>{request.date}</strong>
                      </div>
                    </div>

                    <div className="request-card-footer">
                      <span>📍 {request.dealerLocation}</span>
                      <span>Awaiting dealer response</span>
                    </div>
                  </article>
                ))}
              </div>
            )}

            <p className="dealer-demo-note">
              These are frontend demonstration requests. Live dealer responses
              and request status updates will be available after API integration.
            </p>
          </section>
        )}

        {!showListingForm && activeTab === 'My Profile' && (
          <section className="seller-activity seller-profile-page">
            <div className="activity-heading">
              <div>
                <h2>My Profile</h2>
                <p>Your seller account overview.</p>
              </div>
            </div>

            <div className="seller-profile-card">
              <div className="seller-profile-avatar">S</div>
              <h3>Seller Account</h3>
              <p>Seller</p>

              <div className="profile-summary">
                <div>
                  <span>Total scrap listings</span>
                  <strong>{listings.length}</strong>
                </div>
                <div>
                  <span>Dealer requests</span>
                  <strong>{requests.length}</strong>
                </div>
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}

export default SellerDashboard
