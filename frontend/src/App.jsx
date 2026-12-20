import { useEffect, useState } from 'react';
import { apiRequest, postJson } from './services/api.js';
import PatientAttendance from './pages/PatientAttendance.jsx';
import DoctorWeeklyReport from './pages/DoctorWeeklyReport.jsx';
import ClinicAdmin from './pages/ClinicAdmin.jsx';
import SessionFeedback from './pages/SessionFeedback.jsx';
import DoctorFeedback from './pages/DoctorFeedback.jsx';
import { patientApi } from './services/patient-api.js';
import { reportApi } from './services/report-api.js';
import { adminApi } from './services/admin-api.js';
import { feedbackApi } from './services/feedback-api.js';

function Login({ onLogin }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const { user } = await postJson('/auth/login', { email, password });
      onLogin(user);
    } catch (loginError) {
      setError(loginError.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="login-page">
      <section className="login-card">
        <p className="eyebrow">PHYSIOTHERAPY CLINIC</p>
        <h1>Attendance, made simple.</h1>
        <p className="muted">Sign in to check in, follow attendance, or manage your clinic.</p>
        <form onSubmit={submit}>
          <label>Email address<input type="email" autoComplete="username" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
          <label>Password<input type="password" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
          {error && <p className="notice error" role="alert">{error}</p>}
          <button className="primary-button" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
        </form>
      </section>
    </main>
  );
}

export default function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('report');
  const [feedbackSession, setFeedbackSession] = useState(null);

  useEffect(() => {
    apiRequest('/me').then(setUser).catch(() => setUser(null)).finally(() => setLoading(false));
  }, []);

  async function logout() {
    await apiRequest('/auth/logout', { method: 'POST' });
    setUser(null);
  }

  if (loading) return <main className="centered"><p role="status">Loading your account…</p></main>;
  if (!user) return <Login onLogin={setUser} />;

  if (user.role === 'patient') {
    return (
      <div className="app-shell">
        <header className="topbar"><a className="brand" href="/">Physio<span>Care</span></a><span>{user.displayName}</span><button className="text-button" onClick={logout}>Sign out</button></header>
        {feedbackSession
          ? <SessionFeedback sessionId={feedbackSession} api={feedbackApi} onBack={() => setFeedbackSession(null)} />
          : <PatientAttendance api={patientApi} onFeedback={setFeedbackSession} />}
      </div>
    );
  }

  const tabs = [
    ['report', 'Weekly report'],
    ['admin', 'Patients & sessions'],
    ['feedback', 'Patient feedback'],
  ];
  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="/">Physio<span>Care</span></a>
        <span className="user-chip">{user.displayName} · Doctor</span>
        <button className="text-button" onClick={logout}>Sign out</button>
      </header>
      <nav className="tabbar" aria-label="Doctor navigation">
        {tabs.map(([id, label]) => <button key={id} className={tab === id ? 'tab active' : 'tab'} onClick={() => setTab(id)}>{label}</button>)}
      </nav>
      {tab === 'report' && <DoctorWeeklyReport api={reportApi} />}
      {tab === 'admin' && <ClinicAdmin api={adminApi} />}
      {tab === 'feedback' && <DoctorFeedback api={feedbackApi} sessionsApi={adminApi} />}
    </div>
  );
}
