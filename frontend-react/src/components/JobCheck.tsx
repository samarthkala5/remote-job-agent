import { useState } from 'react';
import type { JdResult, Lead } from '@rja/shared-types';
import { invoke, messageOf, saveFile } from '../api';
import { Doc } from './common';
import { WhyPanel } from './WhyPanel';

export function JobCheck({ offline, onTrack }: { offline: boolean; onTrack: (lead: Lead) => void }) {
  const [url, setUrl] = useState('');
  const [text, setText] = useState('');
  const [result, setResult] = useState<JdResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function check() {
    setError('');
    setResult(null);
    if (!url.trim() && !text.trim()) return setError('Paste the job text or add a link first.');
    setBusy(true);
    try {
      setResult(await invoke('jd', { url: url.trim(), text }));
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section>
      <p>Paste a job description, or give a link. Pasting works on every site.</p>
      {offline && <p className="note">A link needs the internet. Paste the text to stay offline.</p>}
      <label>
        Link to the job
        <input type="url" value={url} placeholder="https://" onChange={(e) => setUrl(e.target.value)} />
      </label>
      <label>
        Job description
        <textarea value={text} rows={10} maxLength={100_000} onChange={(e) => setText(e.target.value)} />
      </label>
      <button type="button" className="primary" disabled={busy} onClick={() => void check()}>
        Optimize for this job
      </button>
      {busy && <p role="status">Fit report...</p>}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {result && (
        <div className="split">
          <div>
            {result.documents.map((doc, index) => (
              <details key={doc.label} open={index === 0}>
                <summary>{doc.label}</summary>
                <button type="button" onClick={() => saveFile(doc.file.name, doc.content)}>
                  Download
                </button>
                <Doc text={doc.content} />
              </details>
            ))}
          </div>
          <WhyPanel lead={result.job} onTrack={onTrack} />
        </div>
      )}
    </section>
  );
}
