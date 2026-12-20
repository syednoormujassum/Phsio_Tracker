import { apiRequest, patchJson, postJson } from './api.js';

export const adminApi = {
  listPatients: () => apiRequest('/patients'),
  listSessions: () => apiRequest('/sessions'),
  createPatient: (patient) => postJson('/patients', patient),
  updatePatient: (patientId, update) => patchJson(`/patients/${encodeURIComponent(patientId)}`, update),
  createSession: (session) => postJson('/sessions', session),
  updateSession: (sessionId, update) => patchJson(`/sessions/${encodeURIComponent(sessionId)}`, update),
  correctAttendance: (attendanceId, correction) => patchJson(
    `/attendance/${encodeURIComponent(attendanceId)}`,
    correction,
  ),
};
