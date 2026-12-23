import { useEffect, useState, useSyncExternalStore } from 'react';
import type { Lead, Meta, RunResult } from '@rja/shared-types';
import { invoke, messageOf } from './api';
import { DailyRun, type Settings } from './components/DailyRun';
import { History } from './components/History';
import { JobCheck } from './components/JobCheck';
import { Profile } from './components/Profile';
import { Tracker } from './components/Tracker';

const TABS = ['Daily run', 'Check one job', 'Tracker', 'History', 'Profile'] as const;

function subscribeNetwork(changed: () => void) {
  window.addEventListener('online', changed);
  window.addEventListener('offline', changed);
  return () => {
    window.removeEventListener('online', changed);
    window.removeEventListener('offline', changed);
  };
}

export function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [startError, setStartError] = useState('');
  const [tab, setTab] = useState<(typeof TABS)[number]>('Daily run');
  const [settings, setSettings] = useState<Settings>({ offline: false, hideSkips: true, roles: [], days: 14 });
  const [result, setResult] = useState<RunResult | null>(null);
  const [notice, setNotice] = useState('');
  const connected = useSyncExternalStore(subscribeNetwork, () => navigator.onLine);
  const set = (change: Partial<Settings>) => setSettings((current) => ({ ...current, ...change }));

  useEffect(() => {
    invoke('meta', {}).then(
      (value) => {
        setMeta(value);
        set({ days: value.default_days, roles: value.roles.map((role) => role.id) });
      },
      (error) => setStartError(messageOf(error)),
    );
  }, []);

  async function track(lead: Lead) {
    const values = {
      company: lead.company,
      role: lead.title,
      link: lead.url,
      source: lead.source,
      contact: lead.contact?.value ?? '',
      contact_link: lead.contact?.source_url ?? '',
    };
    try {
      await invoke('trackerAdd', { offline: settings.offline, values });
      setNotice(`Added ${lead.title} to the tracker.`);
    } catch (error) {
      setNotice(messageOf(error));
    }
  }

  if (startError)
    return (
      <main>
        <p role="alert" className="error">
          {startError}
        </p>
      </main>
    );
  if (!meta)
    return (
      <main>
        <p role="status">Starting...</p>
      </main>
    );

  return (
    <div className="layout">
      <aside className="settings">
        <h2>Settings</h2>
        <label className="check">
          <input type="checkbox" checked={settings.offline} onChange={(e) => set({ offline: e.target.checked })} />
          Offline sample mode
        </label>
        <p className="note">Uses made-up jobs and emails. No internet, no logins.</p>
        <fieldset>
          <legend>Roles</legend>
          {meta.roles.map((role) => (
            <label key={role.id} className="check">
              <input
                type="checkbox"
                checked={settings.roles.includes(role.id)}
                onChange={(e) =>
                  set({
                    roles: e.target.checked
                      ? [...settings.roles, role.id]
                      : settings.roles.filter((id) => id !== role.id),
                  })
                }
              />
              {role.label}
            </label>
          ))}
        </fieldset>
        <label className="check">
          <input type="checkbox" checked={settings.hideSkips} onChange={(e) => set({ hideSkips: e.target.checked })} />
          Hide jobs to skip
        </label>
        <label>
          Days of email to read: {settings.days}
          <input type="range" min={1} max={60} value={settings.days} onChange={(e) => set({ days: Number(e.target.value) })} />
        </label>
        <p className="note">
          Email login: {meta.email_configured ? 'found in .env' : 'not set up yet'}
          <br />
          GitHub token: {meta.github_token_configured ? 'found' : 'not set, not required'}
        </p>
      </aside>
      <main>
        <h1>Remote Job Agent</h1>
        <p>
          Finds remote jobs, scores them against your real experience and drafts the messages. It never sends, applies or
          posts. You do that.
        </p>
        {settings.offline && <p className="banner">Offline sample mode: made-up jobs, no internet.</p>}
        {!connected && !settings.offline && (
          <p className="banner warning">No internet connection. Turn on offline sample mode to look around.</p>
        )}
        <nav aria-label="Screens">
          {TABS.map((name) => (
            <button key={name} type="button" aria-current={tab === name ? 'page' : undefined} onClick={() => setTab(name)}>
              {name}
            </button>
          ))}
        </nav>
        {notice && (
          <p role="status" className="ok">
            {notice}
          </p>
        )}
        {/* Daily run and job check stay mounted so their results survive a tab change. */}
        <div hidden={tab !== 'Daily run'}>
          <DailyRun settings={settings} meta={meta} result={result} onResult={setResult} onTrack={(lead) => void track(lead)} />
        </div>
        <div hidden={tab !== 'Check one job'}>
          <JobCheck offline={settings.offline} onTrack={(lead) => void track(lead)} />
        </div>
        {tab === 'Tracker' && <Tracker offline={settings.offline} statuses={meta.tracker_statuses} />}
        {tab === 'History' && <History />}
        {tab === 'Profile' && <Profile />}
      </main>
    </div>
  );
}
