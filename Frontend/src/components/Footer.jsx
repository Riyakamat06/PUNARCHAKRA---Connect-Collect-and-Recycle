import './Footer.css'

function Footer() {
  return (
    <footer className="main-footer">
      <div className="footer-content">
        <h3>Punarchakra</h3>
        <p>Giving waste a new purpose through smarter recycling.</p>
        <span>Connect • Collect • Recycle</span>
      </div>

      <div className="footer-bottom">
        © {new Date().getFullYear()} Punarchakra. All rights reserved.
      </div>
    </footer>
  )
}

export default Footer