
import { useState } from 'react';
import {
  registerUser,
  loginUser,
  getCurrentUser
} from './services/authService';

import './Auth.css';

function Auth({ onBack, onLogin }) {
  const [isLogin, setIsLogin] = useState(true);
  const [role, setRole] = useState('Seller');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [phone, setPhone] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();

    setError('');

    if (!email.trim() || !password.trim()) {
      setError('Please enter your email and password.');
      return;
    }

    if (!isLogin && !name.trim()) {
      setError('Please enter your full name.');
      return;
    }

    if (!isLogin && !phone.trim()) {
      setError('Please enter your phone number.');
      return;
    }

    if (!isLogin && role === 'Admin') {
      setError('Administrator accounts cannot be registered publicly.');
      return;
    }

    setLoading(true);

    try {
      let response;

      if (isLogin) {
        response = await loginUser({
          email: email.trim().toLowerCase(),
          password
        });
      } else {
        await registerUser({
          name: name.trim(),
          email: email.trim().toLowerCase(),
          password,
          phone: phone.replace(/\D/g, ''),
          role: role.toUpperCase()
        });

        // Automatically log in after successful registration
        response = await loginUser({
          email: email.trim().toLowerCase(),
          password
        });
      }

      // Get user details if login response doesn't contain them
      let user = response.user;

      if (!user) {
        user = await getCurrentUser();
      }

      // Normalize user details
      const loggedInUser = {
        ...user,
        name: user.name || user.full_name || name || email.split('@')[0],
        email: user.email || email.trim().toLowerCase(),
        role: user.role || role
      };

      // Verify selected account type
      if (
        loggedInUser.role.toLowerCase() !== role.toLowerCase()
      ) {
        throw new Error('The selected account type does not match your account.');
      }

      localStorage.setItem('user', JSON.stringify(loggedInUser));

      onLogin(loggedInUser);

    } catch (err) {
      setError(
        err.message ||
        err.detail ||
        'Something went wrong. Please try again.'
      );
    } finally {
      setLoading(false);
    }
  };

  const handleModeChange = () => {
    setIsLogin(previous => !previous);
    setName('');
    setPhone('');
    setPassword('');
    setShowPassword(false);
    setRole('Seller');
    setError('');
  };

  return (
    <main className="auth-page">

      {/* LEFT VISUAL SECTION */}
      <section className="auth-visual">

        <button
          type="button"
          className="auth-back"
          onClick={onBack}
        >
          ← Back to Home
        </button>

        <div className="auth-brand">
          <span className="brand-icon">♻</span>
          PUNARCHAKRA
        </div>

        <div className="auth-visual-content">
          <span className="auth-eyebrow">
            A SMARTER WAY TO RECYCLE
          </span>

          <h1>
            Waste less.
            <br />
            Value more.
          </h1>

          <p>
            Connect with trusted recycling dealers and give
            recyclable materials a meaningful second life.
          </p>

          <div className="auth-feature">
            <span>✓</span>
            Responsible recycling
          </div>

          <div className="auth-feature">
            <span>✓</span>
            Trusted dealer connections
          </div>

          <div className="auth-feature">
            <span>✓</span>
            A cleaner tomorrow
          </div>
        </div>

        <div className="auth-visual-footer">
          BUILDING A MORE SUSTAINABLE FUTURE
        </div>
      </section>

      {/* RIGHT FORM SECTION */}
      <section className="auth-form-section">

        <div className="auth-card">

          <div className="auth-mobile-brand">
            ♻ PUNARCHAKRA
          </div>

          <div className="auth-heading">
            <span className="auth-eyebrow">
              {isLogin ? 'WELCOME BACK' : 'GET STARTED'}
            </span>

            <h2>
              {isLogin
                ? 'Sign in to your account'
                : 'Create your account'}
            </h2>

            <p>
              {isLogin
                ? 'Enter your details to access your dashboard.'
                : 'Join our community and start making a difference.'}
            </p>
          </div>

          <form onSubmit={handleSubmit}>

            {!isLogin && (
              <>
                <label htmlFor="auth-name">Full name</label>

                <input
                  id="auth-name"
                  type="text"
                  placeholder="Enter your full name"
                  value={name}
                  onChange={e => setName(e.target.value)}
                  required
                />
              </>
            )}

            <label htmlFor="auth-email">Email address</label>

            <input
              id="auth-email"
              type="email"
              placeholder="you@example.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              required
            />

            {!isLogin && (
              <>
                <label htmlFor="auth-phone">Phone number</label>

                <input
                  id="auth-phone"
                  type="tel"
                  placeholder="Enter your phone number"
                  value={phone}
                  onChange={e => setPhone(e.target.value)}
                  required
                />
              </>
            )}

            <label htmlFor="auth-password">Password</label>

            <div className="password-field">
              <input
                id="auth-password"
                type={showPassword ? 'text' : 'password'}
                placeholder="Enter your password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                minLength={8}
                required
              />

              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword(previous => !previous)}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>

            <label htmlFor="auth-role">Account type</label>

            <select
              id="auth-role"
              value={role}
              onChange={e => setRole(e.target.value)}
            >
              <option value="Seller">Seller</option>
              <option value="Dealer">Dealer</option>

              {isLogin && (
                <option value="Admin">Administrator</option>
              )}
            </select>

            {error && (
              <p className="auth-error" role="alert">
                {error}
              </p>
            )}

            <button
              className="auth-submit"
              type="submit"
              disabled={loading}
            >
              {loading
                ? 'Please wait...'
                : isLogin
                  ? 'Sign in to account →'
                  : 'Create account →'}
            </button>

          </form>

          <div className="auth-switch">
            {isLogin
              ? "Don't have an account?"
              : 'Already have an account?'}

            <button
              type="button"
              onClick={handleModeChange}
              disabled={loading}
            >
              {isLogin ? 'Create account' : 'Sign in'}
            </button>
          </div>

          <div className="auth-security">
            <span>♢</span>
            Your account details are handled securely.
          </div>

        </div>
      </section>
    </main>
  );
}

export default Auth;
