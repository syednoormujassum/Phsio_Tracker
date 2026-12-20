import { useEffect, useState } from 'react';

export default function DoctorFeedback({ api, sessionsApi }) {
  const [sessions, setSessions] = useState([]);
  const [selected, setSelected] = useState('');
  const [feedback, setFeedback] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    sessionsApi.listSessions()
      .then(({ sessions: rows }) => {
        setSessions(rows);
        setSelected(rows[0]?.id ?? '');
      })
      .catch((loadError) => setError(loadError.message))
      .finally(() => setLoading(false));
  }, [sessionsApi]);

  useEffect(() => {
    if (!selected) return;
    setError('');
    api.listForSession(selected)
      .then(({ feedback: rows }) => setFeedback(rows))
      .catch((loadError) => setError(loadError.message));
  }, [api, selected]);

  if (loading) return <main className="content"><p role="status">Loading feedback…</p></main>;
  return (
    <main className="content">
      <section className="page-heading"><div><p className="eyebrow">PATIENT VOICE</p><h1>Session feedback</h1><p className="muted">Read patient-confirmed English feedback. Original audio is never available here.</p></div></section>
      {error && <p className="notice error" role="alert">{error}</p>}
      <section className="card">
        <label className="select-label">Session
          <select value={selected} onChange={(event) => setSelected(event.target.value)}>
            <option value="">Choose a session</option>
            {sessions.map((session) => <option key={session.id} value={session.id}>{session.title} · {new Date(session.startsAt).toLocaleDateString()}</option>)}
          </select>
        </label>
        {selected && feedback.length === 0 && <p className="muted">No feedback has been submitted for this session.</p>}
        {feedback.map((item) => <article className="feedback-entry" key={item.id}><p>{item.englishText}</p><small>{item.sourceLanguage.toUpperCase()} · {new Date(item.createdAt).toLocaleString()}</small></article>)}
      </section>
    </main>
  );
}
