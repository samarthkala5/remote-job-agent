import { useState } from 'react';
import type { Lead } from '@rja/shared-types';
import { WhyPanel } from './WhyPanel';

interface Props {
  leads: Lead[];
  hideSkips: boolean;
  onTrack: (lead: Lead) => void;
}

export function LeadTable({ leads, hideSkips, onTrack }: Props) {
  const [selected, setSelected] = useState<number | null>(null);
  // Order and scores are exactly as Python returned them.
  const rows = hideSkips ? leads.filter((lead) => lead.verdict !== 'skip') : leads;
  if (!rows.length) return <p className="note">Nothing to show. Try again tomorrow, or turn off "Hide jobs to skip".</p>;
  const lead = selected === null ? undefined : rows[selected];
  return (
    <div className="split">
      <div className="scroll">
        <table aria-label="Ranked jobs">
          <thead>
            <tr>
              <th>Score</th>
              <th>Verdict</th>
              <th>Role</th>
              <th>Company</th>
              <th>Location</th>
              <th>You have</th>
              <th>Missing</th>
              <th>Check first</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={`${row.company}-${row.title}-${row.url}`} aria-selected={index === selected}>
                <td>{row.score}</td>
                <td>{row.action || row.verdict}</td>
                <td>
                  <button type="button" className="link" onClick={() => setSelected(index)}>
                    {row.title}
                  </button>
                </td>
                <td>{row.company}</td>
                <td>{row.location || 'not stated'}</td>
                <td>{row.matched_skills.join(', ')}</td>
                <td>{row.missing_skills.join(', ')}</td>
                <td>{row.flags.map((flag) => flag.text).join('; ')}</td>
                <td>{row.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {lead ? <WhyPanel lead={lead} onTrack={onTrack} /> : <p className="note">Pick a role to see why it got its score.</p>}
    </div>
  );
}
