import { useNavigate } from 'react-router-dom'
import './NotFound.css'

function NotFound() {
  const navigate = useNavigate()

  return (
    <div className="not-found-page">
      <div className="not-found-content">
        <h1>404</h1>
        <h2>Page Not Found</h2>
        <p>
          Sorry! The page you are looking for doesn't exist
          or may have been moved.
        </p>

        <button onClick={() => navigate('/')}>
          Back to Home
        </button>
      </div>
    </div>
  )
}

export default NotFound