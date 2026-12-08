import React, { useState, useEffect } from 'react';
import { FiEye, FiEyeOff, FiArrowRight, FiShield, FiActivity, FiZap } from 'react-icons/fi';
import { authAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import '../styles/Auth.css';
import Logo from '../components/Logo';

const errorText = (error, fallback) =>
  error.response?.data?.error || (error.response ? fallback : 'Cannot reach the server. Is the backend running?');

function PasswordInput({ value, onChange, placeholder, autoComplete, autoFocus }) {
  const [show, setShow] = useState(false);
  return (
    <div className="auth-password">
      <input
        type={show ? 'text' : 'password'}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        autoComplete={autoComplete}
        autoFocus={autoFocus}
        required
      />
      <button type="button" onClick={() => setShow(!show)} title={show ? 'Hide password' : 'Show password'}>
        {show ? <FiEyeOff size={16} /> : <FiEye size={16} />}
      </button>
    </div>
  );
}

function Brand() {
  return (
    <div className="auth-brand">
      <Logo variant="full" size={30} />
    </div>
  );
}

// A quiet product moment beside the form: a live-looking score and three reason codes.
function Showcase() {
  const score = 742;
  const pct = score / 1000;
  const r = 84;
  const arc = Math.PI * r;
  return (
    <aside className="auth-showcase" aria-hidden="true">
      <div className="auth-showcase-inner">
        <p className="auth-eyebrow">AI-Credit decision</p>
        <h2 className="auth-showcase-title">Every score,<br />explained.</h2>
        <div className="auth-gauge">
          <svg viewBox="0 0 200 112" width="100%">
            <path d={`M16 100 A ${r} ${r} 0 0 1 184 100`} fill="none" stroke="rgba(255,255,255,0.12)" strokeWidth="10" strokeLinecap="round" />
            <path d={`M16 100 A ${r} ${r} 0 0 1 184 100`} fill="none" stroke="#4e99a3" strokeWidth="10" strokeLinecap="round"
              strokeDasharray={arc} strokeDashoffset={arc * (1 - pct)} className="auth-gauge-arc" />
          </svg>
          <div className="auth-gauge-value">
            <span>{score}</span>
            <small>Good · low risk</small>
          </div>
        </div>
        <ul className="auth-reasons">
          <li><b>+64</b> High EcoCash transaction volume</li>
          <li><b>+41</b> Stable location pattern</li>
          <li className="neg"><b>−22</b> High debt-to-income ratio</li>
        </ul>
        <div className="auth-pillars">
          <span><FiZap size={14} /> Straight-through approval</span>
          <span><FiShield size={14} /> Fraud screen</span>
          <span><FiActivity size={14} /> Fairness monitor</span>
        </div>
      </div>
    </aside>
  );
}

// ---------------------------------------------------------------------------
// Change password (forced on first login, or opened from the sidebar)
// ---------------------------------------------------------------------------
export function ChangePassword({ forced = false, onClose }) {
  const { user, signIn, logout } = useAuth();
  const [form, setForm] = useState({ current: '', next: '', confirm: '' });
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (form.next !== form.confirm) {
      setError('The new passwords do not match');
      return;
    }
    setSaving(true);
    try {
      const response = await authAPI.changePassword(form.current, form.next);
      signIn(response.data.token, response.data.user);
      if (!forced) {
        alert('Your password has been changed.');
        onClose && onClose();
      }
    } catch (err) {
      setError(errorText(err, 'Could not change the password'));
    } finally {
      setSaving(false);
    }
  };

  const content = (
    <form onSubmit={handleSubmit} className="auth-form">
      {forced && (
        <p className="auth-info">
          Welcome, <strong>{user?.full_name}</strong>. Please choose your own password before you continue.
        </p>
      )}
      <label>{forced ? 'Temporary password' : 'Current password'}</label>
      <PasswordInput value={form.current} onChange={update('current')} autoComplete="current-password" autoFocus />
      <label>New password</label>
      <PasswordInput value={form.next} onChange={update('next')} autoComplete="new-password" />
      <label>Confirm new password</label>
      <PasswordInput value={form.confirm} onChange={update('confirm')} autoComplete="new-password" />
      <small className="auth-hint">At least 8 characters, with both letters and numbers.</small>
      {error && <div className="auth-error">{error}</div>}
      <button type="submit" className="auth-button" disabled={saving}>
        {saving ? 'Saving…' : 'Change password'}
      </button>
      {forced ? (
        <button type="button" className="auth-link" onClick={logout}>Log out</button>
      ) : (
        <button type="button" className="auth-link" onClick={onClose}>Cancel</button>
      )}
    </form>
  );

  if (forced) {
    return (
      <div className="auth-page">
        <main className="auth-pane">
          <div className="auth-card">
            <Brand />
            <h1 className="auth-title">Choose your password</h1>
            {content}
          </div>
        </main>
        <Showcase />
      </div>
    );
  }
  return (
    <div className="sw-overlay" onClick={onClose}>
      <div className="sw-modal auth-modal" onClick={(e) => e.stopPropagation()}>
        <h2 className="auth-title">Change password</h2>
        {content}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Login and first-time setup
// ---------------------------------------------------------------------------
function Login() {
  const { signIn, notice } = useAuth();
  const [needsSetup, setNeedsSetup] = useState(null);
  const [form, setForm] = useState({ username: '', password: '', full_name: '', email: '', confirm: '' });
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    authAPI.setupStatus()
      .then(response => setNeedsSetup(response.data.needs_setup))
      .catch(() => {
        setNeedsSetup(false);
        setError('Cannot reach the server. Is the backend running?');
      });
  }, []);

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.value });

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const response = await authAPI.login(form.username.trim(), form.password);
      signIn(response.data.token, response.data.user);
    } catch (err) {
      setError(errorText(err, 'Could not log in'));
    } finally {
      setBusy(false);
    }
  };

  const handleSetup = async (e) => {
    e.preventDefault();
    setError('');
    if (form.password !== form.confirm) {
      setError('The passwords do not match');
      return;
    }
    setBusy(true);
    try {
      const response = await authAPI.setup({
        full_name: form.full_name, username: form.username.trim(), email: form.email, password: form.password
      });
      signIn(response.data.token, response.data.user);
    } catch (err) {
      setError(errorText(err, 'Could not complete setup'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-page">
      <main className="auth-pane">
        <div className="auth-card">
          <Brand />
          {needsSetup === null ? (
            <div className="sw-spinner" style={{ margin: '48px auto' }} />
          ) : needsSetup ? (
            <>
              <h1 className="auth-title">Set up Loan Africa</h1>
              <p className="auth-lede">
                No staff accounts exist yet. Create the first <strong>Administrator</strong>; add the rest of the team from Admin afterwards.
              </p>
              <form onSubmit={handleSetup} className="auth-form">
                <label>Full name</label>
                <input type="text" value={form.full_name} onChange={update('full_name')} required autoFocus />
                <label>Username</label>
                <input type="text" value={form.username} onChange={update('username')} placeholder="e.g. t.moyo" required />
                <label>Email (optional)</label>
                <input type="email" value={form.email} onChange={update('email')} />
                <label>Password</label>
                <PasswordInput value={form.password} onChange={update('password')} autoComplete="new-password" />
                <label>Confirm password</label>
                <PasswordInput value={form.confirm} onChange={update('confirm')} autoComplete="new-password" />
                <small className="auth-hint">At least 8 characters, with both letters and numbers.</small>
                {error && <div className="auth-error">{error}</div>}
                <button type="submit" className="auth-button" disabled={busy}>
                  {busy ? 'Creating…' : <>Create Administrator <FiArrowRight size={16} /></>}
                </button>
              </form>
            </>
          ) : (
            <>
              <h1 className="auth-title">Welcome back</h1>
              <p className="auth-lede">Sign in to decide, disburse and monitor with explainable AI.</p>
              {notice && <div className="auth-notice">{notice}</div>}
              <form onSubmit={handleLogin} className="auth-form">
                <label>Username</label>
                <input type="text" value={form.username} onChange={update('username')} autoComplete="username" required autoFocus />
                <label>Password</label>
                <PasswordInput value={form.password} onChange={update('password')} autoComplete="current-password" />
                {error && <div className="auth-error">{error}</div>}
                <button type="submit" className="auth-button" disabled={busy}>
                  {busy ? 'Signing in…' : <>Sign in <FiArrowRight size={16} /></>}
                </button>
                <small className="auth-hint center">Forgot your password? Ask an administrator to reset it.</small>
              </form>
            </>
          )}
          <a className="auth-portal-link" href="/track">Borrower? Track your application <FiArrowRight size={14} /></a>
        </div>
      </main>
      <Showcase />
    </div>
  );
}

export default Login;
