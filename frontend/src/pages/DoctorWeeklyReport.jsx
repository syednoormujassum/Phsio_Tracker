import { useEffect, useState } from 'react';

function previousMonday(timeZone) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const local = Object.fromEntries(parts.filter(({ type }) => type !== 'literal').map(({ type, value }) => [type, value]));
  const date = new Date(Date.UTC(Number(local.year), Number(local.month) - 1, Number(local.day)));
  const daysSinceMonday = (date.getUTCDay() + 6) % 7;
  date.setUTCDate(date.getUTCDate() - daysSinceMonday - 7);
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, '0')}-${String(date.getUTCDate()).padStart(2, '0')}`;
}

function formatTime(value, timeZone) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short', timeZone }).format(new Date(value));
}

export default function DoctorWeeklyReport({ api }) {
  const queryWeek = new URLSearchParams(window.location.search).get('reportWeek');
  const [weekStart, setWeekStart] = useState(/^\d{4}-\d\d-\d\d$/.test(queryWeek ?? '') ? queryWeek : '');
  const [clinicTimeZone, setClinicTimeZone] = useState('');
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [patientId, setPatientId] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [patientReport, setPatientReport] = useState(null);
  const [patients, setPatients] = useState([]);
  const [correction, setCorrection] = useState(null);
  const [correctionReason, setCorrectionReason] = useState('');
  const [busyAttendance, setBusyAttendance] = useState(false);

  useEffect(() => {
    api.getClinic().then((clinic) => {
      setClinicTimeZone(clinic.timeZone);
      if (!weekStart) setWeekStart(previousMonday(clinic.timeZone));
    }).catch((loadError) => {
      setError(loadError.message);
      setLoading(false);
    });
  }, [api]);

  useEffect(() => {
    api.listPatients().then(({ patients: rows }) => setPatients(rows)).catch((loadError) => setError(loadError.message));
  }, [api]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError('');
    if (!weekStart) return () => { active = false; };
    api.getWeeklyReport(weekStart)
      .then((result) => { if (active) setReport(result); })
      .catch((loadError) => { if (active) { setReport(null); setError(loadError.message); } })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [api, weekStart]);

  async function loadPatientReport(event) {
    event.preventDefault();
    setPatientReport(null);
    setError('');
    try {
      setPatientReport(await api.getPatientAttendance(patientId, from, to));
    } catch (loadError) {
      setError(loadError.message);
    }
  }

  async function submitCorrection(event) {
    event.preventDefault();
    if (!correction) return;
    setBusyAttendance(true);
    setError('');
    try {
      await api.correctAttendance(correction.attendanceId, {
        status: correction.status,
        reason: correctionReason,
      });
      setCorrection(null);
      setCorrectionReason('');
      setReport(await api.getWeeklyReport(weekStart));
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setBusyAttendance(false);
    }
  }

  return (
    <main className="content">
      <section className="page-heading report-heading">
        <div><p className="eyebrow">CLINIC OVERVIEW</p><h1>Weekly attendance</h1><p className="muted">Review participation and follow up with patients who may need support.</p></div>
        <label className="week-picker">Week starting Monday<input type="date" value={weekStart} onChange={(event) => setWeekStart(event.target.value)} /></label>
      </section>
      {clinicTimeZone && <p className="muted">Clinic time zone: {clinicTimeZone}</p>}
      {loading && <p role="status">Loading report…</p>}
      {error && <p className="notice error" role="alert">{error}</p>}
      {!loading && report && (
        <>
          <div className="stats-grid">
            <article className="stat-card"><span>Sessions</span><strong>{report.totals.sessions}</strong></article>
            <article className="stat-card"><span>Present</span><strong>{report.totals.present}</strong></article>
            <article className="stat-card"><span>Absent</span><strong>{report.totals.absent}</strong></article>
            <article className="stat-card"><span>Attendance rate</span><strong>{report.totals.rate}%</strong></article>
          </div>
          {report.emailStatus === 'failed' && <p className="notice warning">The report is ready, but the email notification could not be delivered ({report.lastErrorCode}).</p>}
          <section className="card">
            <h2>Sessions · {report.weekStart} to {report.weekEnd}</h2>
            {report.sessions.length === 0 ? <p className="muted">No sessions were scheduled this week.</p> : report.sessions.map((session) => (
              <article className="report-session" key={session.id}>
                <div className="session-title"><h3>{session.title}</h3><span>{formatTime(session.startsAt, session.timeZone)}</span></div>
                <div className="table-scroll"><table><thead><tr><th>Patient</th><th>Attendance</th><th>Check-in</th><th>Correction</th></tr></thead><tbody>
                  {session.patients.map((person) => <tr key={person.patientId}><td>{person.displayName}</td><td><span className={`status ${person.status}`}>{person.status}</span></td><td>{person.checkInAt ? formatTime(person.checkInAt, session.timeZone) : '—'}</td><td>{person.attendanceId && <button className="text-button" onClick={() => { setCorrection({ attendanceId: person.attendanceId, status: person.status === 'present' ? 'absent' : 'present', patientName: person.displayName }); setCorrectionReason(''); }}>Correct</button>}</td></tr>)}
                </tbody></table></div>
                {correction && session.patients.some(({ attendanceId }) => attendanceId === correction.attendanceId) && (
                  <form className="inline-form correction-form" onSubmit={submitCorrection}>
                    <p>Correct {correction.patientName} to <strong>{correction.status}</strong>.</p>
                    <label>Reason<input required maxLength="500" value={correctionReason} onChange={(event) => setCorrectionReason(event.target.value)} /></label>
                    <button className="primary-button small" disabled={busyAttendance}>{busyAttendance ? 'Saving…' : 'Save correction'}</button>
                    <button type="button" className="text-button" onClick={() => setCorrection(null)}>Cancel</button>
                  </form>
                )}
              </article>
            ))}
          </section>
        </>
      )}
      <section className="card">
        <h2>Patient attendance trends</h2>
        <form className="inline-form" onSubmit={loadPatientReport}>
          <label>Patient<select required value={patientId} onChange={(event) => setPatientId(event.target.value)}><option value="">Choose patient</option>{patients.map((person) => <option key={person.id} value={person.id}>{person.displayName}</option>)}</select></label>
          <label>From<input type="date" required value={from} onChange={(event) => setFrom(event.target.value)} /></label>
          <label>To<input type="date" required value={to} onChange={(event) => setTo(event.target.value)} /></label>
          <button className="secondary-button">View range</button>
        </form>
        {patientReport && <p role="status">{patientReport.patient.displayName}: {patientReport.totals.present} present, {patientReport.totals.absent} absent, {patientReport.totals.rate}% attendance.</p>}
      </section>
    </main>
  );
}
