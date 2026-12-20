import { useCallback, useEffect, useState } from 'react';

function formatTime(value, timeZone) {
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone,
  }).format(new Date(value));
}

export default function PatientAttendance({ api, onFeedback }) {
  const [sessions, setSessions] = useState([]);
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busySession, setBusySession] = useState(null);

  const load = useCallback(async () => {
    setError('');
    try {
      const [sessionResult, attendanceResult] = await Promise.all([api.listSessions(), api.listAttendance()]);
      setSessions(sessionResult.sessions);
      setHistory(attendanceResult.records);
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => { void load(); }, [load]);

  async function checkIn(session) {
    setBusySession(session.id);
    setMessage('');
    setError('');
    try {
      await api.checkIn(session.id);
      setMessage(`Your attendance for ${session.title} has been recorded.`);
      await load();
    } catch (checkInError) {
      setError(checkInError.message);
    } finally {
      setBusySession(null);
    }
  }

  if (loading) return <main className="content"><p role="status">Loading sessions…</p></main>;
  return (
    <main className="content">
      <section className="page-heading">
        <div><p className="eyebrow">YOUR VISITS</p><h1>Session attendance</h1><p className="muted">Check in when you arrive and keep track of your sessions.</p></div>
      </section>
      {message && <p className="notice success" role="status">{message}</p>}
      {error && <p className="notice error" role="alert">{error}</p>}
      <section className="card">
        <h2>Your sessions</h2>
        {sessions.length === 0 ? <p className="muted">No sessions are currently on your schedule.</p> : (
          <ul className="session-list">
            {sessions.map((session) => (
              <li className="session-row" key={session.id}>
                <div><h3>{session.title}</h3><p className="muted">{formatTime(session.startsAt, session.timeZone)}</p></div>
                <div className="row-actions">
                  {session.status === 'cancelled' && <span className="status cancelled">Cancelled</span>}
                  {session.attendanceStatus && <span className={`status ${session.attendanceStatus}`}>{session.attendanceStatus}</span>}
                  {session.status === 'scheduled' && !session.attendanceStatus && (
                    <button className="primary-button small" disabled={busySession === session.id} onClick={() => checkIn(session)}>
                      {busySession === session.id ? 'Checking in…' : 'Check in'}
                    </button>
                  )}
                  {session.attendanceStatus === 'present' && onFeedback && <button className="secondary-button small" onClick={() => onFeedback(session.id)}>Give feedback</button>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card">
        <h2>Attendance history</h2>
        {history.length === 0 ? <p className="muted">Your attendance history will appear here.</p> : (
          <div className="table-scroll"><table><thead><tr><th>Session</th><th>Date</th><th>Status</th></tr></thead><tbody>
            {history.map((record) => <tr key={record.id}><td>{record.title}</td><td>{formatTime(record.startsAt, record.timeZone)}</td><td><span className={`status ${record.status}`}>{record.status}</span></td></tr>)}
          </tbody></table></div>
        )}
      </section>
    </main>
  );
}
