import { apiRequest, postJson } from './api.js';

export const feedbackApi = {
  transcribe: (sessionId, audio, languageHint, recordingDurationMs) => {
    const body = new FormData();
    body.set('audio', audio, 'session-feedback.webm');
    body.set('consentForProcessing', 'true');
    body.set('recordingDurationMs', String(recordingDurationMs));
    if (languageHint) body.set('languageHint', languageHint);
    return apiRequest(`/sessions/${encodeURIComponent(sessionId)}/feedback/transcriptions`, {
      method: 'POST',
      body,
    });
  },
  submit: (sessionId, feedback) => postJson(`/sessions/${encodeURIComponent(sessionId)}/feedback`, feedback),
  listForSession: (sessionId) => apiRequest(`/sessions/${encodeURIComponent(sessionId)}/feedback`),
};
