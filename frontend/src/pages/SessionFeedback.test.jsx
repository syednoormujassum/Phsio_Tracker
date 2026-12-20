import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import SessionFeedback from './SessionFeedback.jsx';

describe('SessionFeedback', () => {
  it('shows the external-processing consent notice before enabling recording', () => {
    render(<SessionFeedback api={{}} sessionId="session-1" />);
    expect(screen.getByText(/sent to the clinic-approved processor only after your consent/i)).toBeInTheDocument();
    expect(screen.getByRole('checkbox', { name: /I consent/i })).not.toBeChecked();
  });
});
