// One way to call the agent. In the desktop app it goes over IPC, in a browser over HTTP.
import { operations, type Invoke, type OperationName } from '@rja/shared-types';

export type Reply = { ok: true; data: unknown } | { ok: false; error: string };

declare global {
  interface Window {
    rja?: { invoke: (operation: OperationName, input: unknown) => Promise<Reply> };
  }
}

async function overHttp(name: OperationName, input: object): Promise<unknown> {
  const { method, path } = operations[name];
  const query = method === 'GET' ? new URLSearchParams(Object.entries(input).map(([k, v]) => [k, String(v)])) : null;
  let response: Response;
  try {
    response = await fetch(`/api${path}${query?.size ? `?${query}` : ''}`, {
      method,
      ...(method === 'POST' && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(input) }),
    });
  } catch {
    throw new Error('Cannot reach the local server. Start it with npm start.');
  }
  const data = (await response.json().catch(() => null)) as { error?: string } | null;
  if (!response.ok || !data) throw new Error(data?.error ?? `The server answered ${response.status}.`);
  return data;
}

export const invoke = (async (name, input) => {
  if (!window.rja) return overHttp(name, input);
  const reply = await window.rja.invoke(name, input);
  if (!reply.ok) throw new Error(reply.error);
  return reply.data;
}) as Invoke;

export const messageOf = (error: unknown): string => (error instanceof Error ? error.message : String(error));

export function saveFile(name: string, content: string): void {
  const link = document.createElement('a');
  link.href = URL.createObjectURL(new Blob([content], { type: 'text/plain;charset=utf-8' }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
