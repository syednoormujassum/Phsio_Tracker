import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import PatientAttendance from './PatientAttendance.jsx';

describe('PatientAttendance', () => {
  it('shows a loading state while the session list is fetched', () => {
    render(<PatientAttendance api={{
      listSessions: () => new Promise(() => {}),
      listAttendance: () => new Promise(() => {}),
    }} />);
    expect(screen.getByRole('status')).toHaveTextContent(/loading sessions/i);
  });
});
