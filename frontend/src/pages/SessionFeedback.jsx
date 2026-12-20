import { useEffect, useRef, useState } from 'react';

const MAX_RECORDING_MS = 120000;

export default function SessionFeedback({ api, sessionId, onBack = () => {} }) {
  const [consent, setConsent] = useState(false);
  const [language, setLanguage] = useState('ur');
  const [recording, setRecording] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const timeoutRef = useRef(null);
  const recordingStartedAtRef = useRef(0);

  useEffect(() => () => {
    clearTimeout(timeoutRef.current);
    recorderRef.current?.state === 'recording' && recorderRef.current.stop();
    streamRef.current?.getTracks().forEach((track) => track.stop());
    chunksRef.current = [];
  }, []);

  async function processRecording(blob, durationMs) {
    setProcessing(true);
    setError('');
    try {
      setDraft(await api.transcribe(sessionId, blob, language, durationMs));
    } catch (processingError) {
      setError(processingError.message);
    } finally {
      setProcessing(false);
      chunksRef.current = [];
      blob = null;
    }
  }

  async function startRecording() {
    setError('');
    setDraft(null);
    try {
      if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
        throw new Error('Audio recording is not supported in this browser.');
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const preferredType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : '';
      const recorder = new MediaRecorder(stream, preferredType ? { mimeType: preferredType } : undefined);
      recorderRef.current = recorder;
      chunksRef.current = [];
      recorder.ondataavailable = (event) => {
        if (event.data.size) chunksRef.current.push(event.data);
      };
      recorder.onerror = () => setError('The recording could not be completed. Please try again.');
      recorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        streamRef.current = null;
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
        const durationMs = Math.min(Date.now() - recordingStartedAtRef.current, MAX_RECORDING_MS);
        if (blob.size) void processRecording(blob, durationMs);
        else setError('No audio was captured. Please try again.');
      };
      recorder.start();
      recordingStartedAtRef.current = Date.now();
      setRecording(true);
      timeoutRef.current = setTimeout(() => recorder.stop(), MAX_RECORDING_MS);
    } catch (recordingError) {
      streamRef.current?.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
      setError(recordingError.name === 'NotAllowedError'
        ? 'Microphone access was denied. Allow microphone access or cancel.'
        : recordingError.message);
    }
  }

  function stopRecording() {
    clearTimeout(timeoutRef.current);
    if (recorderRef.current?.state === 'recording') {
      recorderRef.current.stop();
      setRecording(false);
    }
  }

  async function submitFeedback(event) {
    event.preventDefault();
    setError('');
    try {
      await api.submit(sessionId, {
        sourceLanguage: draft.sourceLanguage,
        englishText: draft.englishText,
      });
      setDraft(null);
      setConsent(false);
      onBack();
    } catch (submitError) {
      setError(submitError.message);
    }
  }

  return (
    <main className="content narrow-content">
      <button className="text-button back-button" onClick={onBack}>← Back to sessions</button>
      <section className="card feedback-card">
        <p className="eyebrow">YOUR VOICE, YOUR WORDS</p>
        <h1>Session feedback</h1>
        <p className="muted">Share a short comment about your physiotherapy session. Your confirmed English text will be shared with your doctor.</p>
        <div className="notice privacy-notice">
          Audio is sent to the clinic-approved processor only after your consent so it can prepare an English result. The app does not save the recording.
        </div>
        {!draft && (
          <>
            <label className="select-label">Language spoken
              <select value={language} onChange={(event) => setLanguage(event.target.value)} disabled={recording || processing}>
                <option value="ur">Urdu</option><option value="hi">Hindi</option><option value="en">English</option>
              </select>
            </label>
            <label className="check-row consent-row">
              <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} disabled={recording || processing} />
              I consent to sending this recording for transcription and translation.
            </label>
            {!recording
              ? <button className="primary-button" disabled={!consent || processing} onClick={startRecording}>{processing ? 'Preparing English text…' : 'Start recording'}</button>
              : <button className="primary-button recording-button" onClick={stopRecording}>Stop and review</button>}
          </>
        )}
        {recording && <p className="notice warning" role="status">Recording in progress. It will stop automatically after 2 minutes.</p>}
        {processing && <p role="status">Transcribing and translating your recording…</p>}
        {error && <p className="notice error" role="alert">{error}</p>}
        {draft && (
          <form onSubmit={submitFeedback} className="stack-form draft-form">
            <label>Recognized speech ({draft.sourceLanguage.toUpperCase()})<textarea readOnly rows="4" value={draft.sourceText} /></label>
            <label>English text for your doctor<textarea required maxLength="5000" rows="5" value={draft.englishText} onChange={(event) => setDraft({ ...draft, englishText: event.target.value })} /></label>
            <p className="muted">Review and correct the English text. Nothing is submitted until you confirm.</p>
            <div className="row-actions"><button className="secondary-button" type="button" onClick={() => setDraft(null)}>Discard draft</button><button className="primary-button">Confirm and submit</button></div>
          </form>
        )}
      </section>
    </main>
  );
}
