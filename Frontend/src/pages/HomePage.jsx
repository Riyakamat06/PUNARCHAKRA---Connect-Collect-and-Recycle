import './HomePage.css'

function HomePage({ onGetStarted, onLogin }) {
  const features = [
    {
      icon: '♻️',
      title: 'Easy Scrap Listing',
      description:
        'List your recyclable materials with weight, category and pickup location.'
    },
    {
      icon: '🔍',
      title: 'Smart Dealer Search',
      description:
        'Find suitable dealers based on material, distance, price and reliability.'
    },
    {
      icon: '📦',
      title: 'Pickup Management',
      description:
        'Manage pickup requests and track their progress easily.'
    },
    {
      icon: '🌱',
      title: 'Sustainable Future',
      description:
        'Help reduce waste and encourage responsible recycling.'
    }
  ]

  return (
    <div className="home-page">
      <header className="home-header">
        <div className="home-brand">
          <div className="home-logo">P</div>
          <div>
            <h2>Punarchakra</h2>
            <span>Connect • Collect • Recycle</span>
          </div>
        </div>

        <button className="home-login-btn" onClick={onLogin}>
          Login
        </button>
      </header>

      <main>
        <section className="home-hero">
          <div className="home-hero-content">
            <span className="home-tagline">
              ♻️ A Smarter Way to Recycle
            </span>

            <h1>
              Give Waste a <span>New Purpose.</span>
            </h1>

            <p>
              Connect with verified scrap dealers, list recyclable
              materials and make recycling easier with Punarchakra.
            </p>

            <button
              className="home-primary-btn"
              onClick={onGetStarted || onLogin}
            >
              Get Started →
            </button>
          </div>

          <div className="home-hero-image">
            <img
              src="/images/hero.png"
              alt="Recycling and environmental sustainability"
              onError={(event) => {
                event.currentTarget.style.display = 'none'
              }}
            />
            <div className="home-image-caption">
              Small Actions. Greener Future.
            </div>
          </div>
        </section>

        <section className="home-features">
          <div className="home-section-heading">
            <span>WHAT WE OFFER</span>
            <h2>Making Recycling Simple</h2>
            <p>
              One platform connecting scrap sellers and recycling dealers.
            </p>
          </div>

          <div className="home-feature-grid">
            {features.map((feature, index) => (
              <article className="home-feature-card" key={index}>
                <div className="home-feature-icon">{feature.icon}</div>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
              </article>
            ))}
          </div>
        </section>

        <section className="home-cta">
          <h2>Ready to Start Recycling?</h2>
          <p>Join Punarchakra and turn recyclable waste into valuable resources.</p>
          <button onClick={onGetStarted || onLogin}>
            Join Punarchakra
          </button>
        </section>
      </main>

      <footer className="home-footer">
        © {new Date().getFullYear()} Punarchakra | Connect • Collect • Recycle
      </footer>
    </div>
  )
}

export default HomePage