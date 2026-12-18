
import { useState } from 'react'
import './DealerDashboard.css'

const materials = ['Metal', 'Wood', 'E-Waste', 'Glass', 'Plastic']

function DealerDashboard({ onLogout }) {
  const [activeTab, setActiveTab] = useState('Overview')

  const [requests, setRequests] = useState([
    {
      id: 'REQ-1001',
      material: 'Metal',
      weight: 25,
      location: 'Vidyanagar, Hubli',
      seller: 'Seller 01',
      date: 'Today',
      status: 'New',
      confirmedWeight: null
    },
    {
      id: 'REQ-1002',
      material: 'Plastic',
      weight: 12,
      location: 'Keshwapur, Hubli',
      seller: 'Seller 02',
      date: 'Yesterday',
      status: 'New',
      confirmedWeight: null
    },
    {
      id: 'REQ-1003',
      material: 'E-Waste',
      weight: 8,
      location: 'Gokul Road, Hubli',
      seller: 'Seller 03',
      date: 'Yesterday',
      status: 'Review',
      confirmedWeight: null
    }
  ])

  const [offers, setOffers] = useState([])

  const [profile, setProfile] = useState({
    businessName: 'Green Recycling Centre',
    location: 'Vidyanagar, Hubli',
    acceptedMaterials: ['Metal', 'Plastic', 'Glass'],
    prices: {
      Metal: 32,
      Wood: 20,
      'E-Waste': 50,
      Glass: 12,
      Plastic: 18
    },
    serviceRadius: 10,
    capacity: 500,
    isVerified: true
  })

  const [editingProfile, setEditingProfile] = useState(false)

  const menuItems = [
    { name: 'Overview', icon: '◫' },
    { name: 'Scrap Requests', icon: '▤' },
    { name: 'My Offers', icon: '⇄' },
    { name: 'Dealer Profile', icon: '♙' }
  ]

  const pendingCount = requests.filter(
    request => ['New', 'Review'].includes(request.status)
  ).length

  const acceptedCount = requests.filter(
    request => ['Accepted', 'Weight Confirmed'].includes(request.status)
  ).length

  const updateRequest = (id, newStatus) => {
    setRequests(previous =>
      previous.map(request =>
        request.id === id
          ? { ...request, status: newStatus }
          : request
      )
    )
  }

  const isCompatible = request => {
    if (!profile.acceptedMaterials.includes(request.material)) {
      return false
    }

    if (request.material === 'E-Waste' && !profile.isVerified) {
      return false
    }

    return true
  }

  const handleAccept = request => {
    if (!isCompatible(request)) {
      alert('This request is not compatible with your dealer profile.')
      return
    }

    updateRequest(request.id, 'Accepted')
  }

  const handleReject = request => {
    const confirmed = window.confirm(
      `Are you sure you want to reject ${request.id}?`
    )

    if (confirmed) {
      updateRequest(request.id, 'Rejected')
    }
  }

  const handleCounterOffer = request => {
    const existingOffer = offers.find(
      offer => offer.requestId === request.id
    )

    if (existingOffer) {
      alert('Only one counter-offer is allowed for each request.')
      return
    }

    if (!isCompatible(request)) {
      alert('This request is not compatible with your dealer profile.')
      return
    }

    const price = window.prompt(
      `Enter your counter-offer price per kg for ${request.material}:`
    )

    if (!price || !Number.isFinite(Number(price)) || Number(price) <= 0) {
      return
    }

    const newOffer = {
      id: `OFF-${Date.now().toString().slice(-6)}`,
      requestId: request.id,
      material: request.material,
      weight: request.weight,
      price: Number(price),
      seller: request.seller,
      status: 'Awaiting Seller'
    }

    setOffers(previous => [newOffer, ...previous])
    updateRequest(request.id, 'Counter Offer Sent')
    setActiveTab('My Offers')
  }

  const handleConfirmWeight = request => {
    const actualWeight = window.prompt(
      `Enter the confirmed actual weight for ${request.material} (kg):`,
      String(request.weight)
    )

    if (
      actualWeight === null ||
      actualWeight.trim() === '' ||
      !Number.isFinite(Number(actualWeight)) ||
      Number(actualWeight) <= 0
    ) {
      alert('Please enter a valid weight greater than zero.')
      return
    }

    setRequests(previous =>
      previous.map(item =>
        item.id === request.id
          ? {
              ...item,
              confirmedWeight: Number(actualWeight),
              status: 'Weight Confirmed'
            }
          : item
      )
    )
  }

  const updateProfile = event => {
    event.preventDefault()

    if (!profile.businessName.trim() || !profile.location.trim()) {
      alert('Please enter your business name and location.')
      return
    }

    if (
      Number(profile.serviceRadius) <= 0 ||
      Number(profile.capacity) <= 0
    ) {
      alert('Service radius and capacity must be greater than zero.')
      return
    }

    setProfile(previous => ({
      ...previous,
      serviceRadius: Number(previous.serviceRadius),
      capacity: Number(previous.capacity)
    }))

    setEditingProfile(false)
    alert('Dealer profile updated successfully in this demo.')
  }

  const toggleMaterial = material => {
    setProfile(previous => ({
      ...previous,
      acceptedMaterials: previous.acceptedMaterials.includes(material)
        ? previous.acceptedMaterials.filter(item => item !== material)
        : [...previous.acceptedMaterials, material]
    }))
  }

  const updatePrice = (material, value) => {
    setProfile(previous => ({
      ...previous,
      prices: {
        ...previous.prices,
        [material]: value
      }
    }))
  }

  return (
    <div className="dealer-dashboard">

      {/* SIDEBAR */}
      <aside className="dealer-sidebar">
        <div className="dealer-logo">
          <span>♻</span>
          <div>
            PUNARCHAKRA
            <small>RECYCLE SMARTER</small>
          </div>
        </div>

        <p className="dealer-sidebar-label">DEALER WORKSPACE</p>

        <nav className="dealer-navigation">
          {menuItems.map(item => (
            <button
              key={item.name}
              className={`dealer-menu-item ${
                activeTab === item.name ? 'active' : ''
              }`}
              onClick={() => setActiveTab(item.name)}
            >
              <span>{item.icon}</span>
              {item.name}

              {item.name === 'Scrap Requests' && pendingCount > 0 && (
                <small className="dealer-menu-count">
                  {pendingCount}
                </small>
              )}
            </button>
          ))}
        </nav>

        <div className="dealer-sidebar-bottom">
          <div className="dealer-help-card">
            <span>🌱</span>
            <strong>Be a part of a greener future.</strong>
            <small>Every material deserves another life.</small>
          </div>

          <button className="dealer-logout" onClick={onLogout}>
            ↪ Sign out
          </button>
        </div>
      </aside>

      {/* MAIN CONTENT */}
      <main className="dealer-main">

        <header className="dealer-header">
          <div>
            <span>DEALER WORKSPACE</span>
            <h1>{activeTab}</h1>
            <p>Manage scrap requests and grow your recycling business.</p>
          </div>

          <div className="dealer-user">
            <div className="dealer-user-avatar">D</div>
            <div>
              <strong>{profile.businessName}</strong>
              <small>Recycling Partner</small>
            </div>
          </div>
        </header>

        {/* OVERVIEW */}
        {activeTab === 'Overview' && (
          <>
            <section className="dealer-welcome">
              <div>
                <span>WELCOME TO YOUR WORKSPACE</span>
                <h2>Make every scrap<br />connection valuable.</h2>
                <p>
                  Review seller requests, manage your offers and
                  build responsible recycling connections.
                </p>
                <button onClick={() => setActiveTab('Scrap Requests')}>
                  View Scrap Requests →
                </button>
              </div>
              <div className="dealer-welcome-icon">♻</div>
            </section>

            <section className="dealer-stats">
              <article className="dealer-stat-card">
                <span>▤</span>
                <p>Total Requests</p>
                <h2>{requests.length}</h2>
                <small>Received requests</small>
              </article>

              <article className="dealer-stat-card">
                <span>◷</span>
                <p>Pending Requests</p>
                <h2>{pendingCount}</h2>
                <small>Awaiting your response</small>
              </article>

              <article className="dealer-stat-card">
                <span>⇄</span>
                <p>My Offers</p>
                <h2>{offers.length}</h2>
                <small>Counter-offers created</small>
              </article>

              <article className="dealer-stat-card">
                <span>✓</span>
                <p>Accepted Requests</p>
                <h2>{acceptedCount}</h2>
                <small>Accepted or confirmed</small>
              </article>
            </section>

            <section className="dealer-content-card">
              <div className="dealer-content-heading">
                <div>
                  <h2>Recent Scrap Requests</h2>
                  <p>Latest requests from sellers.</p>
                </div>
                <button onClick={() => setActiveTab('Scrap Requests')}>
                  View all →
                </button>
              </div>

              {requests.slice(0, 3).map(request => (
                <div className="dealer-recent-item" key={request.id}>
                  <div className="dealer-recent-icon">♻</div>
                  <div>
                    <strong>{request.material} · {request.weight} kg</strong>
                    <small>{request.location}</small>
                  </div>
                  <span className="dealer-status">{request.status}</span>
                </div>
              ))}
            </section>

            <section className="dealer-content-card">
              <div className="dealer-content-heading">
                <div>
                  <h2>Business Information</h2>
                  <p>Your current dealer profile summary.</p>
                </div>
                <button onClick={() => setActiveTab('Dealer Profile')}>
                  View Profile →
                </button>
              </div>

              <div className="dealer-profile-details">
                <div>
                  <small>Business Name</small>
                  <strong>{profile.businessName}</strong>
                </div>
                <div>
                  <small>Location</small>
                  <strong>{profile.location}</strong>
                </div>
                <div>
                  <small>Service Radius</small>
                  <strong>{profile.serviceRadius} km</strong>
                </div>
                <div>
                  <small>Capacity</small>
                  <strong>{profile.capacity} kg</strong>
                </div>
              </div>
            </section>
          </>
        )}

        {/* SCRAP REQUESTS */}
        {activeTab === 'Scrap Requests' && (
          <section className="dealer-content-card dealer-requests-page">
            <div className="dealer-content-heading">
              <div>
                <h2>Incoming Scrap Requests</h2>
                <p>Review requests and respond to sellers.</p>
              </div>
              <span className="dealer-total-count">
                {requests.length} Requests
              </span>
            </div>

            {requests.length === 0 ? (
              <div className="dealer-empty">
                <span>📦</span>
                <h3>No requests available</h3>
                <p>New seller requests will appear here.</p>
              </div>
            ) : (
              <div className="dealer-request-list">
                {requests.map(request => {
                  const compatible = isCompatible(request)
                  const hasOffer = offers.some(
                    offer => offer.requestId === request.id
                  )

                  return (
                    <article className="dealer-request-card" key={request.id}>
                      <div className="dealer-request-top">
                        <div className="dealer-request-icon">♻</div>

                        <div className="dealer-request-title">
                          <small>{request.id}</small>
                          <h3>{request.material} Scrap</h3>
                        </div>

                        <span className={`dealer-request-status ${
                          request.status.toLowerCase().replaceAll(' ', '-')
                        }`}>
                          {request.status}
                        </span>
                      </div>

                      <div className="dealer-request-details">
                        <div>
                          <small>Seller</small>
                          <strong>{request.seller}</strong>
                        </div>
                        <div>
                          <small>Estimated Weight</small>
                          <strong>{request.weight} kg</strong>
                        </div>
                        <div>
                          <small>Location</small>
                          <strong>{request.location}</strong>
                        </div>
                        <div>
                          <small>Received</small>
                          <strong>{request.date}</strong>
                        </div>
                      </div>

                      {request.confirmedWeight !== null && (
                        <p className="dealer-response-message">
                          Confirmed actual weight:{' '}
                          <strong>{request.confirmedWeight} kg</strong>
                        </p>
                      )}

                      <div className="dealer-request-actions">
                        {['New', 'Review'].includes(request.status) ? (
                          <>
                            {!compatible && (
                              <p className="dealer-response-message">
                                This material is not accepted in your current
                                dealer profile.
                              </p>
                            )}

                            <button
                              className="dealer-accept-btn"
                              disabled={!compatible}
                              onClick={() => handleAccept(request)}
                            >
                              ✓ Accept
                            </button>

                            <button
                              className="dealer-counter-btn"
                              disabled={!compatible || hasOffer}
                              onClick={() => handleCounterOffer(request)}
                            >
                              {hasOffer
                                ? 'Counter-Offer Already Sent'
                                : 'Make Counter-Offer'}
                            </button>

                            <button
                              className="dealer-reject-btn"
                              onClick={() => handleReject(request)}
                            >
                              ✕ Reject
                            </button>
                          </>
                        ) : request.status === 'Accepted' ? (
                          <button
                            className="dealer-accept-btn"
                            onClick={() => handleConfirmWeight(request)}
                          >
                            ✓ Confirm Actual Weight
                          </button>
                        ) : (
                          <p className="dealer-response-message">
                            Request response: <strong>{request.status}</strong>
                          </p>
                        )}
                      </div>
                    </article>
                  )
                })}
              </div>
            )}

            <p className="dealer-demo-message">
              These are sample requests for frontend demonstration.
              Live seller requests will be loaded through the team API.
            </p>
          </section>
        )}

        {/* MY OFFERS */}
        {activeTab === 'My Offers' && (
          <section className="dealer-content-card">
            <div className="dealer-content-heading">
              <div>
                <h2>My Counter-Offers</h2>
                <p>Track the offers you have sent to sellers.</p>
              </div>
              <span className="dealer-total-count">
                {offers.length} Offers
              </span>
            </div>

            {offers.length === 0 ? (
              <div className="dealer-empty">
                <span>🤝</span>
                <h3>No offers created yet</h3>
                <p>
                  You can create a counter-offer while reviewing
                  an incoming scrap request.
                </p>
                <button onClick={() => setActiveTab('Scrap Requests')}>
                  View Requests →
                </button>
              </div>
            ) : (
              <div className="dealer-offer-list">
                {offers.map(offer => (
                  <article className="dealer-offer-card" key={offer.id}>
                    <div>
                      <small>{offer.id}</small>
                      <h3>{offer.material} · {offer.weight} kg</h3>
                      <p>Seller: {offer.seller}</p>
                      <p>Request ID: {offer.requestId}</p>
                      <strong>₹{offer.price}/kg</strong>
                    </div>
                    <span className="dealer-request-status counter-offer-sent">
                      {offer.status}
                    </span>
                  </article>
                ))}
              </div>
            )}

            <p className="dealer-demo-message">
              Only one counter-offer is allowed per request.
              Offer details are stored temporarily in this frontend demo.
            </p>
          </section>
        )}

        {/* DEALER PROFILE */}
        {activeTab === 'Dealer Profile' && (
          <section className="dealer-content-card">
            <div className="dealer-content-heading">
              <div>
                <h2>Dealer Profile</h2>
                <p>Manage your recycling business information.</p>
              </div>

              <button onClick={() => setEditingProfile(!editingProfile)}>
                {editingProfile ? 'Cancel' : 'Edit Profile'}
              </button>
            </div>

            <div className="dealer-profile-card">
              <div className="dealer-profile-avatar">D</div>
              <h2>{profile.businessName}</h2>
              <span>Recycling Partner</span>

              <p>
                Verification Status:{' '}
                <strong>
                  {profile.isVerified ? 'Verified' : 'Not Verified'}
                </strong>
              </p>
            </div>

            {editingProfile ? (
              <form className="dealer-profile-form" onSubmit={updateProfile}>
                <label>Business Name</label>
                <input
                  type="text"
                  value={profile.businessName}
                  onChange={event =>
                    setProfile({
                      ...profile,
                      businessName: event.target.value
                    })
                  }
                  required
                />

                <label>Business Location</label>
                <input
                  type="text"
                  value={profile.location}
                  onChange={event =>
                    setProfile({
                      ...profile,
                      location: event.target.value
                    })
                  }
                  required
                />

                <label>Accepted Materials</label>
                <div className="dealer-material-options">
                  {materials.map(material => (
                    <label key={material}>
                      <input
                        type="checkbox"
                        checked={profile.acceptedMaterials.includes(material)}
                        onChange={() => toggleMaterial(material)}
                      />
                      {material}
                    </label>
                  ))}
                </div>

                <h3>Material Prices (per kg)</h3>

                <div className="dealer-price-grid">
                  {materials.map(material => (
                    <div key={material}>
                      <label>{material} (₹/kg)</label>
                      <input
                        type="number"
                        min="0"
                        value={profile.prices[material]}
                        onChange={event =>
                          updatePrice(material, event.target.value)
                        }
                      />
                    </div>
                  ))}
                </div>

                <label>Service Radius (km)</label>
                <input
                  type="number"
                  min="1"
                  value={profile.serviceRadius}
                  onChange={event =>
                    setProfile({
                      ...profile,
                      serviceRadius: event.target.value
                    })
                  }
                  required
                />

                <label>Maximum Capacity (kg)</label>
                <input
                  type="number"
                  min="1"
                  value={profile.capacity}
                  onChange={event =>
                    setProfile({
                      ...profile,
                      capacity: event.target.value
                    })
                  }
                  required
                />

                <button type="submit" className="dealer-accept-btn">
                  Save Profile
                </button>
              </form>
            ) : (
              <>
                <div className="dealer-profile-details">
                  <div>
                    <small>Account Type</small>
                    <strong>Dealer</strong>
                  </div>
                  <div>
                    <small>Business Location</small>
                    <strong>{profile.location}</strong>
                  </div>
                  <div>
                    <small>Service Radius</small>
                    <strong>{profile.serviceRadius} km</strong>
                  </div>
                  <div>
                    <small>Maximum Capacity</small>
                    <strong>{profile.capacity} kg</strong>
                  </div>
                </div>

                <div className="dealer-profile-materials">
                  <h3>Accepted Materials</h3>
                  {profile.acceptedMaterials.length > 0 ? (
                    <div className="dealer-material-tags">
                      {profile.acceptedMaterials.map(material => (
                        <span key={material}>{material}</span>
                      ))}
                    </div>
                  ) : (
                    <p>No materials selected.</p>
                  )}
                </div>

                <div className="dealer-profile-materials">
                  <h3>Material Prices</h3>
                  {profile.acceptedMaterials.map(material => (
                    <p key={material}>
                      <strong>{material}:</strong> ₹{profile.prices[material]}/kg
                    </p>
                  ))}
                </div>
              </>
            )}

            <p className="dealer-demo-message">
              Profile information is stored temporarily in this frontend demo.
              Dealer verification is managed by the admin.
            </p>
          </section>
        )}

      </main>
    </div>
  )
}

export default DealerDashboard
