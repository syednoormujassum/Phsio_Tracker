import { apiRequest, postJson } from './api.js';

export const patientApi = {
  listSessions: () => apiRequest('/patient/sessions'),
  listAttendance: () => apiRequest('/patient/attendance'),
  checkIn: (sessionId) => postJson(`/sessions/${encodeURIComponent(sessionId)}/check-ins`, {}),
};
