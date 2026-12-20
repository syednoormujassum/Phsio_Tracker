import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import ClinicAdmin from './ClinicAdmin.jsx';

describe('ClinicAdmin', () => {
  it('shows a loading state while loading clinic records', () => {
    render(<ClinicAdmin api={{ listPatients: () => new Promise(() => {}), listSessions: () => new Promise(() => {}) }} />);
    expect(screen.getByRole('status')).toHaveTextContent(/loading clinic/i);
  });
});
