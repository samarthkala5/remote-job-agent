import { useEffect, useState } from 'react';
import type { FileRef } from '@rja/shared-types';
import { invoke, messageOf } from '../api';
import { Files } from './common';

const GROUPS = { leads: 'Lead lists', email: 'Email matches', out: 'Packages, reports and summaries' };

export function History() {
  const [files, setFiles] = useState<FileRef[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    invoke('history', {}).then(
      (result) => setFiles(result.files),
      (problem) => setError(messageOf(problem)),
    );
  }, []);

  return (
    <section>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {files?.length === 0 && <p className="note">No saved results yet. Run something first.</p>}
      {Object.entries(GROUPS).map(([folder, title]) => {
        const group = files?.filter((file) => file.folder === folder) ?? [];
        return group.length ? (
          <div key={folder}>
            <h3>{title}</h3>
            <Files files={group} onError={setError} />
          </div>
        ) : null;
      })}
    </section>
  );
}
