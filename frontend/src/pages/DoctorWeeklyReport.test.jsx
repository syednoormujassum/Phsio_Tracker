import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import DoctorWeeklyReport from './DoctorWeeklyReport.jsx';

describe('DoctorWeeklyReport', () => {
  it('shows an explicit loading state', () => {
    render(<DoctorWeeklyReport api={{
      getWeeklyReport: () => new Promise(() => {}),
      getClinic: () => Promise.resolve({ timeZone: 'Asia/Karachi' }),
      listPatients: () => Promise.resolve({ patients: [] }),
    }} />);
    expect(screen.getByRole('status')).toHaveTextContent(/loading report/i);
  });
});
