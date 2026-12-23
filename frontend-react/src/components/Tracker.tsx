import { useCallback, useEffect, useState, type FormEvent } from 'react';
import type { Application, TrackerField } from '@rja/shared-types';
import { invoke, messageOf, saveFile } from '../api';
import { ExtLink } from './common';

interface Props {
  offline: boolean;
  statuses: string[];
}

export function Tracker({ offline, statuses }: Props) {
  const [rows, setRows] = useState<Application[]>([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      setRows((await invoke('trackerList', { offline })).rows);
    } catch (problem) {
      setError(messageOf(problem));
    }
  }, [offline]);

  useEffect(() => {
    void load();
  }, [load]);

  async function change(action: () => Promise<unknown>) {
    setError('');
    try {
      await action();
    } catch (problem) {
      setError(messageOf(problem));
    }
    await load();
  }

  const save = (row: Application, field: TrackerField, value: string) => {
    if (value !== row[field]) void change(() => invoke('trackerUpdate', { offline, id: row.id, values: { [field]: value } }));
  };

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const values = Object.fromEntries(['company', 'role', 'link'].map((key) => [key, String(data.get(key) ?? '')]));
    void change(async () => {
      await invoke('trackerAdd', { offline, values });
      form.reset();
    });
  }

  async function exportCsv() {
    try {
      const file = await invoke('trackerExport', { offline });
      saveFile(file.filename, file.content);
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  return (
    <section>
      <p>
        Saved on this computer in data/{offline ? 'tracker_offline.csv (sample tracker)' : 'tracker.csv'}. Changes save
        when you leave a field.
      </p>
      <form className="actions" onSubmit={add}>
        <input name="company" aria-label="Company" placeholder="Company" />
        <input name="role" aria-label="Role" placeholder="Role" />
        <input name="link" aria-label="Link" placeholder="Link" />
        <button type="submit">Add row</button>
        <button type="button" onClick={() => void exportCsv()}>
          Export CSV
        </button>
      </form>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!rows.length ? (
        <p className="note">No applications yet. Add one here, or from a job's score panel.</p>
      ) : (
        <div className="scroll">
          <table aria-label="Applications">
            <thead>
              <tr>
                <th>Date</th>
                <th>Company</th>
                <th>Role</th>
                <th>Contact</th>
                <th>Status</th>
                <th>Follow-up 1</th>
                <th>Next step</th>
                <th>Notes</th>
                <th>Remove</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{row.date}</td>
                  <td>{row.company}</td>
                  <td>{row.link ? <ExtLink url={row.link}>{row.role || row.link}</ExtLink> : row.role}</td>
                  <td>{row.contact}</td>
                  <td>
                    <select
                      aria-label={`Status for ${row.company}`}
                      value={row.status}
                      onChange={(e) => save(row, 'status', e.target.value)}
                    >
                      {[...new Set([...statuses, row.status])].map((status) => (
                        <option key={status}>{status}</option>
                      ))}
                    </select>
                  </td>
                  {(['follow_up_1', 'next_step', 'notes'] as const).map((field) => (
                    <td key={field}>
                      <input
                        key={row[field]}
                        aria-label={`${field.replaceAll('_', ' ')} for ${row.company}`}
                        defaultValue={row[field]}
                        maxLength={2000}
                        onBlur={(e) => save(row, field, e.target.value)}
                      />
                    </td>
                  ))}
                  <td>
                    <button
                      type="button"
                      aria-label={`Remove ${row.company}`}
                      onClick={() => void change(() => invoke('trackerDelete', { offline, id: row.id }))}
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
