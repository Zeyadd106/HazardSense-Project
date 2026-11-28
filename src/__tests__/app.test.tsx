import { beforeEach, describe, expect, it } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import App from '../App';

function renderAt(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>
  );
}

describe('HazardSense Frontend', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.className = '';
    document.documentElement.setAttribute('dir', 'ltr');
    document.documentElement.setAttribute('lang', 'en');
  });

  it('redirects unauthenticated users to login and signs in to dashboard', () => {
    renderAt('/alerts');
    expect(screen.getByText('Sign in to your account')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }));
    expect(screen.getByText('Safety Overview')).toBeInTheDocument();
    expect(localStorage.getItem('hazardsense_user')).toContain('manager@hazardsense.io');
  });

  it('switches to Arabic RTL and translates secondary views', () => {
    localStorage.setItem(
      'hazardsense_user',
      JSON.stringify({
        name: 'Tariq Al-Mansoor',
        nameAr: 'طارق المنصور',
        email: 'manager@hazardsense.io',
        role: 'Safety Manager',
        roleAr: 'مدير السلامة',
        avatarUrl: '/avatar.jpg',
      })
    );

    renderAt('/alerts');
    fireEvent.click(screen.getByRole('button', { name: 'AR' }));

    expect(document.documentElement.getAttribute('dir')).toBe('rtl');
    expect(screen.getByRole('heading', { name: 'التنبيهات' })).toBeInTheDocument();
    expect(screen.getAllByText('تأكيد الاستلام').length).toBeGreaterThan(0);
  });

  it('acknowledges an alert and updates reactive dashboard KPIs', () => {
    localStorage.setItem(
      'hazardsense_user',
      JSON.stringify({
        name: 'Tariq Al-Mansoor',
        nameAr: 'طارق المنصور',
        email: 'manager@hazardsense.io',
        role: 'Safety Manager',
        roleAr: 'مدير السلامة',
        avatarUrl: '/avatar.jpg',
      })
    );

    renderAt('/dashboard');
    expect(screen.getByText('3 Active')).toBeInTheDocument();

    const ackButtons = screen.getAllByRole('button', { name: 'Acknowledge' });
    fireEvent.click(ackButtons[0]);

    expect(screen.getByText('2 Active')).toBeInTheDocument();
    const persistedAlerts = JSON.parse(localStorage.getItem('hazardsense_alerts') || '[]');
    expect(persistedAlerts[0].status).toBe('acknowledged');
  });

  it('closes Reset Password modal on Escape key', () => {
    renderAt('/login');
    fireEvent.click(screen.getByRole('button', { name: 'Forgot password?' }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('nudges polygon vertices with keyboard arrow keys in Zones & Rules', () => {
    localStorage.setItem(
      'hazardsense_user',
      JSON.stringify({
        name: 'Tariq Al-Mansoor',
        nameAr: 'طارق المنصور',
        email: 'manager@hazardsense.io',
        role: 'Safety Manager',
        roleAr: 'مدير السلامة',
        avatarUrl: '/avatar.jpg',
      })
    );

    renderAt('/zones-rules');
    const vertex = screen.getByRole('slider', { name: /Vertex 1 \(472, 386\)/i });
    fireEvent.keyDown(vertex, { key: 'ArrowRight', shiftKey: true });

    expect(screen.getByRole('slider', { name: /Vertex 1 \(482, 386\)/i })).toBeInTheDocument();
  });

  it('switches Analytics dataset between Last 7 Days and Last 30 Days', () => {
    localStorage.setItem(
      'hazardsense_user',
      JSON.stringify({
        name: 'Tariq Al-Mansoor',
        nameAr: 'طارق المنصور',
        email: 'manager@hazardsense.io',
        role: 'Safety Manager',
        roleAr: 'مدير السلامة',
        avatarUrl: '/avatar.jpg',
      })
    );

    renderAt('/analytics');
    expect(screen.getByText('Total: 105')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Last 30 Days' }));
    expect(screen.getByText('Total: 300')).toBeInTheDocument();
    expect(screen.getAllByText('W1').length).toBeGreaterThan(0);
  });
});
