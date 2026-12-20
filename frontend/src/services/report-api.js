import { apiRequest, patchJson } from './api.js';

export const reportApi = {
  getClinic: () => apiRequest('/clinic'),
  getWeeklyReport: (weekStart) => apiRequest(`/reports/weekly/${encodeURIComponent(weekStart)}`),
  getPatientAttendance: (patientId, from, to) => apiRequest(
    `/patients/${encodeURIComponent(patientId)}/attendance?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`,
  ),
  listPatients: () => apiRequest('/patients'),
  correctAttendance: (attendanceId, correction) => patchJson(`/attendance/${encodeURIComponent(attendanceId)}`, correction),
  listSessions: () => apiRequest('/reports/sessions'),
};
