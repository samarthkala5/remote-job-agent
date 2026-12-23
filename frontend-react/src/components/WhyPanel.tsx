import type { Lead } from '@rja/shared-types';
import { ExtLink } from './common';

const PARTS = { skills: 'Skills', meaning: 'Meaning', experience: 'Experience', title: 'Title' };

export function WhyPanel({ lead, onTrack }: { lead: Lead; onTrack?: (lead: Lead) => void }) {
  return (
    <aside className="why" aria-label="Why this score">
      <h3>
        {lead.title}
        {lead.company && `, ${lead.company}`}
      </h3>
      <p>
        <strong>{lead.score}/100</strong> <span className={`verdict ${lead.verdict.replace(' ', '-')}`}>{lead.verdict}</span>
        {lead.url && (
          <>
            {' '}
            <ExtLink url={lead.url}>Open the post</ExtLink>
          </>
        )}
      </p>
      {onTrack && (
        <button type="button" onClick={() => onTrack(lead)}>
          Add to tracker
        </button>
      )}

      <h4>Score parts</h4>
      <ul className="parts">
        {lead.breakdown.map((part) => (
          <li key={part.part}>
            <span>{PARTS[part.part]}</span>
            <progress value={part.value} max={1} aria-label={`${PARTS[part.part]} match`} />
            <span>
              {part.value.toFixed(2)} x {part.weight.toFixed(2)}
            </span>
          </li>
        ))}
      </ul>
      <p className="note">Meaning is measured with {lead.semantic}. The score is not your chance of getting hired.</p>

      <h4>Check first</h4>
      {lead.flags.length ? (
        <ul>
          {lead.flags.map((flag) => (
            <li key={`${flag.code}-${flag.text}`}>
              <strong>{flag.level === 'block' ? 'Stop' : 'Ask'}:</strong> {flag.text}
            </li>
          ))}
        </ul>
      ) : (
        <p>Nothing found. Read the post yourself before applying.</p>
      )}

      <h4>Skills you have</h4>
      <ul>
        {lead.proof.map((item) => (
          <li key={item.skill}>
            <strong>{item.skill}:</strong>{' '}
            {item.fact ? `${item.fact} (${item.org})` : 'on your skills list, but no project line shows it.'}
          </li>
        ))}
        {!lead.proof.length && <li>None of the skills it names.</li>}
      </ul>

      <h4>Missing. Do not add these unless they are true</h4>
      <p>{lead.missing_skills.join(', ') || 'Nothing the skill list recognises.'}</p>

      {lead.contact && (
        <>
          <h4>Contact</h4>
          <p>
            {lead.contact.value} ({lead.contact.role}, {lead.contact.confidence} confidence)
          </p>
        </>
      )}
      <h4>What the post says</h4>
      <blockquote>{lead.excerpt}</blockquote>
    </aside>
  );
}
