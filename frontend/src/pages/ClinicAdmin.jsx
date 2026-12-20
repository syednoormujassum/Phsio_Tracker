import { useCallback, useEffect, useState } from 'react';

function toUtc(value) {
  return value ? new Date(value).toISOString() : '';
}

function toLocalInput(value) {
  const date = new Date(value);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 16);
}

export default function ClinicAdmin({ api }) {
  const [patients, setPatients] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [patient, setPatient] = useState({ displayName: '', email: '', temporaryPassword: '' });
  const [session, setSession] = useState({ title: '', startsAt: '', endsAt: '', patientIds: [] });
  const [editingSession, setEditingSession] = useState(null);

  const load = useCallback(async () => {
    setError('');
    try {
      const [patientResult, sessionResult] = await Promise.all([api.listPatients(), api.listSessions()]);
      setPatients(patientResult.patients);
      setSessions(sessionResult.sessions);
    } catch (loadError) {
      setError(loadError.message);
    } finally {
      setLoading(false);
    }
  }, [api]);

  useEffect(() => { void load(); }, [load]);

  async function createPatient(event) {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await api.createPatient(patient);
      setPatient({ displayName: '', email: '', temporaryPassword: '' });
      setMessage('Patient account created. Provide the temporary password through your clinic-approved channel.');
      await load();
    } catch (createError) {
      setError(createError.message);
    }
  }

  async function createSession(event) {
    event.preventDefault();
    setError('');
    setMessage('');
    try {
      await api.createSession({
        title: session.title,
        startsAt: toUtc(session.startsAt),
        endsAt: toUtc(session.endsAt),
        patientIds: session.patientIds,
      });
      setSession({ title: '', startsAt: '', endsAt: '', patientIds: [] });
      setMessage('Session scheduled.');
      await load();
    } catch (createError) {
      setError(createError.message);
    }
  }

  async function saveSession(event) {
    event.preventDefault();
    setError('');
    try {
      await api.updateSession(editingSession.id, {
        title: editingSession.title,
        startsAt: toUtc(editingSession.startsAt),
        endsAt: toUtc(editingSession.endsAt),
        patientIds: editingSession.patientIds,
      });
      setEditingSession(null);
      setMessage('Session and roster updated.');
      await load();
    } catch (saveError) {
      setError(saveError.message);
    }
  }

  if (loading) return <main className="content"><p role="status">Loading clinic administration…</p></main>;
  return (
    <main className="content">
      <section className="page-heading"><div><p className="eyebrow">CLINIC SETUP</p><h1>Patients & sessions</h1><p className="muted">Maintain the active roster and upcoming session schedule.</p></div></section>
      {message && <p className="notice success" role="status">{message}</p>}
      {error && <p className="notice error" role="alert">{error}</p>}
      <div className="two-column">
        <section className="card">
          <h2>Add a patient</h2>
          <form onSubmit={createPatient} className="stack-form">
            <label>Patient name<input required maxLength="160" value={patient.displayName} onChange={(event) => setPatient({ ...patient, displayName: event.target.value })} /></label>
            <label>Email<input type="email" required value={patient.email} onChange={(event) => setPatient({ ...patient, email: event.target.value })} /></label>
            <label>Temporary password<input type="password" required minLength="12" value={patient.temporaryPassword} onChange={(event) => setPatient({ ...patient, temporaryPassword: event.target.value })} /><small>At least 12 characters. Share it securely with the patient.</small></label>
            <button className="primary-button">Create patient</button>
          </form>
        </section>
        <section className="card">
          <h2>Schedule a session</h2>
          <form onSubmit={createSession} className="stack-form">
            <label>Session name<input required maxLength="160" value={session.title} onChange={(event) => setSession({ ...session, title: event.target.value })} /></label>
            <label>Starts<input type="datetime-local" required value={session.startsAt} onChange={(event) => setSession({ ...session, startsAt: event.target.value })} /></label>
            <label>Ends<input type="datetime-local" required value={session.endsAt} onChange={(event) => setSession({ ...session, endsAt: event.target.value })} /></label>
            <fieldset><legend>Enroll patients</legend>{patients.filter(({ active }) => active).map((person) => (
              <label className="check-row" key={person.id}><input type="checkbox" checked={session.patientIds.includes(person.id)} onChange={(event) => setSession({
                ...session,
                patientIds: event.target.checked ? [...session.patientIds, person.id] : session.patientIds.filter((id) => id !== person.id),
              })} />{person.displayName}</label>
            ))}</fieldset>
            <button className="primary-button">Create session</button>
          </form>
        </section>
      </div>
      <section className="card">
        <h2>Patient directory</h2>
        {patients.length === 0 ? <p className="muted">No patient accounts yet.</p> : <div className="table-scroll"><table><thead><tr><th>Name</th><th>Email</th><th>Account</th><th>Action</th></tr></thead><tbody>
          {patients.map((person) => <tr key={person.id}><td>{person.displayName}</td><td>{person.email}</td><td>{person.active ? 'Active' : 'Inactive'}</td><td><button className="text-button" onClick={async () => { await api.updatePatient(person.id, { active: !person.active }); await load(); }}>{person.active ? 'Deactivate' : 'Activate'}</button></td></tr>)}
        </tbody></table></div>}
      </section>
      <section className="card">
        <h2>Scheduled sessions</h2>
        {sessions.length === 0 ? <p className="muted">No sessions scheduled yet.</p> : sessions.map((item) => (
          <article className="session-row session-admin-row" key={item.id}>
            {editingSession?.id === item.id ? (
              <form className="stack-form session-edit-form" onSubmit={saveSession}>
                <label>Session name<input required value={editingSession.title} onChange={(event) => setEditingSession({ ...editingSession, title: event.target.value })} /></label>
                <label>Starts<input type="datetime-local" required value={editingSession.startsAt} onChange={(event) => setEditingSession({ ...editingSession, startsAt: event.target.value })} /></label>
                <label>Ends<input type="datetime-local" required value={editingSession.endsAt} onChange={(event) => setEditingSession({ ...editingSession, endsAt: event.target.value })} /></label>
                <fieldset><legend>Session roster</legend>{patients.filter(({ active }) => active).map((person) => (
                  <label className="check-row" key={person.id}><input type="checkbox" checked={editingSession.patientIds.includes(person.id)} onChange={(event) => setEditingSession({
                    ...editingSession,
                    patientIds: event.target.checked ? [...editingSession.patientIds, person.id] : editingSession.patientIds.filter((id) => id !== person.id),
                  })} />{person.displayName}</label>
                ))}</fieldset>
                <div className="row-actions"><button className="primary-button small">Save changes</button><button type="button" className="text-button" onClick={() => setEditingSession(null)}>Cancel edit</button></div>
              </form>
            ) : (
              <>
                <div><h3>{item.title}</h3><p className="muted">{new Date(item.startsAt).toLocaleString()} · {item.enrolledCount} enrolled</p></div>
                {item.status === 'scheduled' && <div className="row-actions">
                  <button className="text-button" onClick={() => setEditingSession({
                    id: item.id,
                    title: item.title,
                    startsAt: toLocalInput(item.startsAt),
                    endsAt: toLocalInput(item.endsAt),
                    patientIds: item.patients.map(({ id }) => id),
                  })}>Edit session</button>
                  <button className="text-button" onClick={async () => { await api.updateSession(item.id, { status: 'cancelled' }); await load(); }}>Cancel session</button>
                </div>}
                {item.status === 'cancelled' && <span className="status cancelled">Cancelled</span>}
              </>
            )}
          </article>
        ))}
      </section>
    </main>
  );
}
