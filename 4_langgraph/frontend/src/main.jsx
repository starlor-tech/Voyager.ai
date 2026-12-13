import React, { useState, useEffect, useRef } from 'react';
import ReactDOM from 'react-dom/client';
import './index.css';
import TravelBookingDashboard from './TravelBookingDashboard';

const API_BASE = 'http://localhost:8000';
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || '';

function SixDigitOtpInput({ value, onChange, disabled = false }) {
  const inputsRef = useRef([]);
  const digits = Array.from({ length: 6 }, (_, i) => value[i] || '');

  const handleChange = (index, rawVal) => {
    const clean = rawVal.replace(/\D/g, '');
    if (!clean) {
      const next = [...digits];
      next[index] = '';
      onChange(next.join(''));
      return;
    }

    // Support pasting or autofilling multiple digits into a single box
    if (clean.length > 1) {
      const next = [...digits];
      for (let i = 0; i < clean.length && index + i < 6; i++) {
        next[index + i] = clean[i];
      }
      onChange(next.join(''));
      const focusIdx = Math.min(5, index + clean.length);
      inputsRef.current[focusIdx]?.focus();
      return;
    }

    const next = [...digits];
    next[index] = clean[0];
    onChange(next.join(''));
    if (index < 5) {
      inputsRef.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (index, e) => {
    if (e.key === 'Backspace' && !digits[index] && index > 0) {
      const next = [...digits];
      next[index - 1] = '';
      onChange(next.join(''));
      inputsRef.current[index - 1]?.focus();
    } else if (e.key === 'ArrowLeft' && index > 0) {
      inputsRef.current[index - 1]?.focus();
    } else if (e.key === 'ArrowRight' && index < 5) {
      inputsRef.current[index + 1]?.focus();
    }
  };

  const handlePaste = (e) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    onChange(pasted);
    const focusIdx = Math.min(5, pasted.length);
    inputsRef.current[focusIdx]?.focus();
  };

  return (
    <div className="flex items-center justify-between gap-2 my-2" onPaste={handlePaste}>
      {digits.map((digit, idx) => (
        <input
          key={idx}
          ref={(el) => (inputsRef.current[idx] = el)}
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          disabled={disabled}
          value={digit}
          onChange={(e) => handleChange(idx, e.target.value)}
          onKeyDown={(e) => handleKeyDown(idx, e)}
          aria-label={`OTP digit ${idx + 1}`}
          className="w-11 h-12 text-center text-lg font-extrabold text-slate-900 bg-slate-50 border-2 border-slate-300 focus:border-[#006CE4] focus:bg-white rounded-xl outline-none transition"
        />
      ))}
    </div>
  );
}

function AuthPortal({ onAuthSuccess }) {
  // 'login' | 'register' | 'verify_existing'
  const [mode, setMode] = useState('login');
  const [userId, setUserId] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [rememberMe, setRememberMe] = useState(true);
  const [otp, setOtp] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');

  const googleBtnRef = useRef(null);

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setErrorMsg('');
    setStatusMsg('');
    setOtp('');
    setOtpSent(nextMode === 'verify_existing');
  };

  useEffect(() => {
    if (!GOOGLE_CLIENT_ID || mode === 'verify_existing') return;

    let intervalId = null;

    const initGoogleButton = () => {
      if (!window.google?.accounts?.id || !googleBtnRef.current) return false;

      window.google.accounts.id.initialize({
        client_id: GOOGLE_CLIENT_ID,
        callback: async (response) => {
          setLoading(true);
          setErrorMsg('');
          try {
            const res = await fetch(`${API_BASE}/auth/google`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ credential: response.credential }),
            });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) {
              setErrorMsg(data.detail || 'Google Sign-In failed.');
              return;
            }
            localStorage.setItem('token', data.access_token);
            onAuthSuccess(data.access_token);
          } catch {
            setErrorMsg('Cannot reach backend server at http://localhost:8000.');
          } finally {
            setLoading(false);
          }
        },
      });

      googleBtnRef.current.innerHTML = '';
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: 'outline',
        size: 'large',
        width: 340,
        text: 'continue_with',
        shape: 'pill',
      });
      return true;
    };

    if (!initGoogleButton()) {
      intervalId = setInterval(() => {
        if (initGoogleButton()) clearInterval(intervalId);
      }, 250);
    }

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [mode, onAuthSuccess]);

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    if (otp.length !== 6) {
      setErrorMsg('Please enter all 6 digits of your verification OTP.');
      return;
    }
    setLoading(true);
    setErrorMsg('');
    setStatusMsg('');

    try {
      const res = await fetch(`${API_BASE}/auth/verify-otp`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          otp: otp.trim(),
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setErrorMsg(data.detail || 'OTP verification failed.');
        return;
      }
      if (data.access_token) {
        localStorage.setItem('token', data.access_token);
        onAuthSuccess(data.access_token);
      } else {
        setStatusMsg(data.message || 'Verified! Please sign in.');
        switchMode('login');
      }
    } catch {
      setErrorMsg('Cannot reach backend server at http://localhost:8000.');
    } finally {
      setLoading(false);
    }
  };

  const handleLoginOrRegister = async (e) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg('');
    setStatusMsg('');

    try {
      if (mode === 'register') {
        const res = await fetch(`${API_BASE}/auth/signup`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            user_id: userId.trim(),
            email: email.trim(),
            password,
          }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setErrorMsg(data.detail || 'Registration failed.');
          return;
        }
        setOtp('');
        setOtpSent(true);
        setStatusMsg(data.message || 'Account created. Enter the 6-digit OTP sent to your email.');
        return;
      }

      // Matches auth.py LoginRequest JSON schema
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          user_id: userId.trim(),
          password,
          remember_me: rememberMe,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (res.status === 403) {
          setErrorMsg(data.detail || 'Please verify your email OTP first.');
        } else {
          setErrorMsg(data.detail || 'Invalid user ID or password.');
        }
        return;
      }
      localStorage.setItem('token', data.access_token);
      if (data.refresh_token) {
        localStorage.setItem('refresh_token', data.refresh_token);
      }
      onAuthSuccess(data.access_token);
    } catch {
      setErrorMsg('Cannot reach backend server at http://localhost:8000.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-[#051329] via-[#0B254E] to-[#133B7C] flex items-center justify-center p-4">
      <div className="bg-white rounded-3xl shadow-2xl max-w-md w-full p-8 border border-slate-200">
        <div className="text-center mb-6">
          <div className="text-3xl font-black tracking-tight text-slate-900">
            Voyager<span className="text-[#006CE4]">AI</span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            AI Travel Deal Comparison, Nearby Explorer & Email Fare Alerts
          </p>
        </div>

        {mode !== 'verify_existing' && (
          <>
            <div className="grid grid-cols-2 bg-slate-100 p-1 rounded-xl mb-5">
              <button
                type="button"
                onClick={() => switchMode('login')}
                className={`py-2 text-xs font-bold rounded-lg transition cursor-pointer ${
                  mode === 'login' ? 'bg-white text-[#006CE4] shadow-sm' : 'text-slate-600'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => switchMode('register')}
                className={`py-2 text-xs font-bold rounded-lg transition cursor-pointer ${
                  mode === 'register' ? 'bg-white text-[#006CE4] shadow-sm' : 'text-slate-600'
                }`}
              >
                Create Account
              </button>
            </div>

            {GOOGLE_CLIENT_ID ? (
              <div className="mb-4">
                <div ref={googleBtnRef} className="flex justify-center" />
                <div className="relative flex py-3 items-center">
                  <div className="flex-grow border-t border-slate-200" />
                  <span className="flex-shrink mx-3 text-[11px] uppercase tracking-wider text-slate-400">
                    or continue with username
                  </span>
                  <div className="flex-grow border-t border-slate-200" />
                </div>
              </div>
            ) : null}
          </>
        )}

        {errorMsg && (
          <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium">
            {errorMsg}
          </div>
        )}
        {statusMsg && (
          <div className="mb-4 p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 text-xs font-medium">
            {statusMsg}
          </div>
        )}

        {(otpSent || mode === 'verify_existing') ? (
          <form onSubmit={handleVerifyOtp} className="space-y-4">
            <div>
              <h3 className="text-base font-extrabold text-slate-900">Verify Your Email</h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Enter the 6-digit verification code sent to your email address.
              </p>
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">
                Registered Email
              </label>
              <input
                type="email"
                className="w-full border border-slate-300 focus:border-[#006CE4] rounded-xl px-4 py-2.5 text-sm outline-none"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">
                6-Digit Verification Code
              </label>
              <SixDigitOtpInput value={otp} onChange={setOtp} disabled={loading} />
            </div>

            <button
              type="submit"
              disabled={loading || otp.length !== 6}
              className="w-full bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white font-bold py-3 rounded-xl text-sm shadow-lg transition cursor-pointer"
            >
              {loading ? 'Verifying...' : 'Verify OTP & Enter VoyagerAI'}
            </button>

            <button
              type="button"
              onClick={() => switchMode('login')}
              className="w-full text-xs text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              ← Back to Sign In
            </button>
          </form>
        ) : (
          <form onSubmit={handleLoginOrRegister} className="space-y-3.5">
            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">
                User ID
              </label>
              <input
                className="w-full border border-slate-300 focus:border-[#006CE4] rounded-xl px-4 py-2.5 text-sm outline-none"
                placeholder="e.g. rahul_travels"
                minLength={3}
                maxLength={32}
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
                required
              />
            </div>

            {mode === 'register' && (
              <div>
                <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">
                  Email (For OTP, Itineraries & Price-Drop Alerts)
                </label>
                <input
                  type="email"
                  className="w-full border border-slate-300 focus:border-[#006CE4] rounded-xl px-4 py-2.5 text-sm outline-none"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
              </div>
            )}

            <div>
              <label className="block text-[11px] font-bold uppercase text-slate-500 mb-1">
                Password
              </label>
              <input
                type="password"
                className="w-full border border-slate-300 focus:border-[#006CE4] rounded-xl px-4 py-2.5 text-sm outline-none"
                placeholder="Min. 6 characters"
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            {mode === 'login' && (
              <div className="flex items-center justify-between text-xs pt-0.5">
                <label className="flex items-center gap-2 text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={rememberMe}
                    onChange={(e) => setRememberMe(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  Keep me signed in (10 days)
                </label>
                <button
                  type="button"
                  onClick={() => switchMode('verify_existing')}
                  className="text-[#006CE4] hover:underline font-medium cursor-pointer"
                >
                  Verify pending OTP
                </button>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-gradient-to-r from-[#008CFF] to-[#0052D4] hover:from-[#0077E6] hover:to-[#0044B8] text-white font-bold py-3 rounded-xl text-sm shadow-lg transition cursor-pointer"
            >
              {loading
                ? 'Please wait...'
                : mode === 'login'
                ? 'Sign In to VoyagerAI'
                : 'Create Account & Send 6-Digit OTP'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

function App() {
  const [token, setToken] = useState(() => localStorage.getItem('token') || '');

  // Auto-refresh expired access tokens if a 10-day refresh_token is stored
  useEffect(() => {
    const refreshToken = localStorage.getItem('refresh_token');
    if (!token && refreshToken) {
      fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })
        .then((res) => (res.ok ? res.json() : Promise.reject()))
        .then((data) => {
          localStorage.setItem('token', data.access_token);
          setToken(data.access_token);
        })
        .catch(() => {
          localStorage.removeItem('refresh_token');
        });
    }
  }, [token]);

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('refresh_token');
    setToken('');
  };

  if (!token) {
    return <AuthPortal onAuthSuccess={(newToken) => setToken(newToken)} />;
  }

  return <TravelBookingDashboard token={token} onLogout={handleLogout} />;
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);