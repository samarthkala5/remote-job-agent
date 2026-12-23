import { useState, type ReactNode } from 'react';
import type { FileRef } from '@rja/shared-types';
import { invoke, messageOf, saveFile } from '../api';

/** Job links come from strangers, so only web addresses become links. */
export function ExtLink({ url, children }: { url: string; children: ReactNode }) {
  return /^https?:\/\//i.test(url) ? (
    <a href={url} target="_blank" rel="noreferrer noopener">
      {children}
    </a>
  ) : (
    <span>{url}</span>
  );
}

/** Saved results are shown as plain text. Nothing from a job post is treated as HTML. */
export function Doc({ text }: { text: string }) {
  return <pre className="doc">{text}</pre>;
}

/** Download buttons and an inline view for saved result files. */
export function Files({ files, onError }: { files: FileRef[]; onError: (message: string) => void }) {
  const [open, setOpen] = useState<{ id: string; content: string } | null>(null);

  async function read(file: FileRef, then: (content: string) => void) {
    try {
      then((await invoke('file', { id: file.id })).content);
    } catch (error) {
      onError(messageOf(error));
    }
  }

  if (!files.length) return null;
  return (
    <>
      <ul className="files">
        {files.map((file) => (
          <li key={file.id}>
            <span>
              {file.name}
              {file.sample && <span className="tag">sample</span>}
            </span>
            <button
              type="button"
              onClick={() =>
                open?.id === file.id ? setOpen(null) : void read(file, (content) => setOpen({ id: file.id, content }))
              }
            >
              {open?.id === file.id ? 'Close' : 'View'}
            </button>
            <button type="button" onClick={() => void read(file, (content) => saveFile(file.name, content))}>
              Download
            </button>
          </li>
        ))}
      </ul>
      {open && <Doc text={open.content} />}
    </>
  );
}
