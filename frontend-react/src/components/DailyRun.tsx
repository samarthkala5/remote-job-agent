import { useState } from 'react';
import type { Lead, Meta, RunKind, RunResult } from '@rja/shared-types';
import { invoke, messageOf } from '../api';
import { Doc, Files } from './common';
import { LeadTable } from './LeadTable';

const ACTIONS: { kind: RunKind; label: string }[] = [
  { kind: 'run_all', label: 'Run all' },
  { kind: 'leads', label: 'Source leads' },
  { kind: 'email', label: 'Scan email' },
  { kind: 'github', label: 'Audit GitHub' },
  { kind: 'research', label: 'Research playbook' },
];

export interface Settings {
  offline: boolean;
  hideSkips: boolean;
  roles: string[];
  days: number;
}

interface Props {
  settings: Settings;
  meta: Meta;
  result: RunResult | null;
  onResult: (result: RunResult | null) => void;
  onTrack: (lead: Lead) => void;
}

export function DailyRun({ settings, meta, result, onResult, onTrack }: Props) {
  const [busy, setBusy] = useState('');
  const [status, setStatus] = useState<{ error: boolean; text: string } | null>(null);
  const fail = (text: string) => setStatus({ error: true, text });

  async function run(kind: RunKind, label: string) {
    setBusy(label);
    setStatus(null);
    onResult(null);
    try {
      // No roles picked means all roles, the same as the Streamlit app.
      const roles = settings.roles.length ? settings.roles : meta.roles.map((role) => role.id);
      onResult(await invoke('run', { kind, offline: settings.offline, roles, days: settings.days }));
      setStatus({ error: false, text: `${label}: done` });
    } catch (error) {
      fail(messageOf(error));
    } finally {
      setBusy('');
    }
  }

  return (
    <section>
      <div className="actions">
        {ACTIONS.map(({ kind, label }) => (
          <button
            key={kind}
            type="button"
            className={kind === 'run_all' ? 'primary' : undefined}
            disabled={Boolean(busy)}
            onClick={() => void run(kind, label)}
          >
            {label}
          </button>
        ))}
      </div>
      {busy && <p role="status">{busy}...</p>}
      {status && (
        <p role={status.error ? 'alert' : 'status'} className={status.error ? 'error' : 'ok'}>
          {status.text}
        </p>
      )}
      {result && (
        <div>
          {result.offline && <p className="note">These results come from made-up sample data. Do not apply to them.</p>}
          {result.kind === 'run_all' && <Doc text={result.notes.join('\n')} />}
          {(result.kind === 'leads' || result.kind === 'email' || result.kind === 'run_all') && (
            <LeadTable leads={result.leads} hideSkips={settings.hideSkips} onTrack={onTrack} />
          )}
          {result.scanned !== null && <p className="note">Emails read: {result.scanned}</p>}
          {Object.keys(result.sources).length > 0 && (
            <p className="note">
              Sources:{' '}
              {Object.entries(result.sources)
                .map(([name, state]) => `${name} (${state})`)
                .join(', ')}
            </p>
          )}
          {result.packages.length > 0 && (
            <>
              <h3>Job packages</h3>
              <Files files={result.packages} onError={fail} />
            </>
          )}
          {result.files.length > 0 && <h3>Saved files</h3>}
          <Files files={result.files} onError={fail} />
          {result.document && <Doc text={result.document} />}
        </div>
      )}
    </section>
  );
}
