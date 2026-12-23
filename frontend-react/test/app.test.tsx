// Component tests with a stand-in for the agent. The end to end tests use the real one.
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Lead } from '@rja/shared-types';
import { App } from '../src/App';

const lead: Lead = {
  title: 'Developer <img src=x onerror=alert(1)>',
  company: 'Sample Co',
  location: '',
  url: 'javascript:alert(1)',
  source: 'jd',
  kind: null,
  action: null,
  score: 61,
  verdict: 'ask first',
  lane: 'backend_python',
  lane_label: 'Backend',
  semantic: 'tfidf',
  breakdown: [{ part: 'skills', value: 0.5, weight: 0.4 }],
  breakdown_text: '',
  matched_skills: ['Python'],
  missing_skills: ['Django'],
  flags: [{ level: 'ask', code: 'region', text: 'Does not say whether they hire in India' }],
  proof: [{ skill: 'Python', fact: null, org: null }],
  contact: null,
  excerpt: 'Text',
};

const calls: [string, unknown][] = [];
const invoke = vi.fn(async (operation: string, input: unknown) => {
  calls.push([operation, input]);
  if (operation === 'meta')
    return {
      ok: true as const,
      data: {
        roles: [{ id: 'backend_python', label: 'Backend' }],
        default_days: 14,
        email_configured: false,
        github_token_configured: false,
        tracker_statuses: ['to apply'],
      },
    };
  if (operation === 'run') {
    if ((input as { kind: string }).kind === 'email') return { ok: false as const, error: 'Email is not set up.' };
    const data = { kind: 'leads', offline: true, leads: [lead], sources: { 'sample file': '1' }, notes: [] };
    return { ok: true as const, data: { ...data, files: [], packages: [], document: null, scanned: null } };
  }
  return { ok: true as const, data: {} };
});

beforeEach(() => {
  calls.length = 0;
  window.rja = { invoke };
});
afterEach(() => {
  cleanup();
  delete window.rja;
});

describe('App', () => {
  it('runs in offline mode and shows why, without turning job text into markup', async () => {
    const { container } = render(<App />);
    fireEvent.click(await screen.findByLabelText('Offline sample mode'));
    fireEvent.click(screen.getByRole('button', { name: 'Source leads' }));
    fireEvent.click(await screen.findByRole('button', { name: lead.title }));
    expect(calls).toContainEqual(['run', { kind: 'leads', offline: true, roles: ['backend_python'], days: 14 }]);
    expect(screen.getByRole('complementary', { name: 'Why this score' }).textContent).toContain('0.50 x 0.40');
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('a')).toBeNull(); // the javascript: address is not a link
  });

  it('shows the message from a failed run', async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Scan email' }));
    expect((await screen.findByRole('alert')).textContent).toBe('Email is not set up.');
  });

  it('says when there is no internet', async () => {
    const online = vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false);
    render(<App />);
    expect(await screen.findByText(/No internet connection/)).toBeTruthy();
    online.mockRestore();
  });

  it('asks for text or a link before checking a job', async () => {
    render(<App />);
    fireEvent.click(await screen.findByRole('button', { name: 'Check one job' }));
    fireEvent.click(screen.getByRole('button', { name: 'Optimize for this job' }));
    expect((await screen.findByRole('alert')).textContent).toContain('Paste the job text');
    expect(calls.map(([name]) => name)).toEqual(['meta']);
  });
});
