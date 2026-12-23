// Calls the Python adapter. Used by the Express routes and by the desktop shell.
import { request } from 'node:http';
import { operations, type Invoke } from '@rja/shared-types';

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export interface PythonClient {
  invoke: Invoke;
  healthy: () => Promise<boolean>;
}

interface Options {
  baseUrl: string;
  token: string;
  /** A live run looks up contacts one request a second, so it can take minutes. */
  timeoutMs?: number;
}

export function createClient({ baseUrl, token, timeoutMs = 600_000 }: Options): PythonClient {
  function send(method: string, url: URL, body?: string): Promise<{ status: number; text: string }> {
    return new Promise((resolve, reject) => {
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      if (body !== undefined) {
        headers['Content-Type'] = 'application/json';
        headers['Content-Length'] = String(Buffer.byteLength(body));
      }
      const req = request(url, { method, headers, signal: AbortSignal.timeout(timeoutMs) }, (res) => {
        const chunks: Buffer[] = [];
        res.on('data', (chunk: Buffer) => chunks.push(chunk));
        res.on('end', () => resolve({ status: res.statusCode ?? 500, text: Buffer.concat(chunks).toString() }));
        res.on('error', reject);
      });
      req.on('error', reject);
      req.end(body);
    });
  }

  async function call(method: string, url: URL, body?: string): Promise<unknown> {
    let response: { status: number; text: string };
    try {
      response = await send(method, url, body);
    } catch {
      throw new ApiError(502, 'The Python agent is not answering.');
    }
    let data: { error?: unknown };
    try {
      data = JSON.parse(response.text) as { error?: unknown };
    } catch {
      throw new ApiError(502, 'The Python agent sent an unreadable answer.');
    }
    if (response.status !== 200) {
      throw new ApiError(response.status, typeof data.error === 'string' ? data.error : 'The agent failed.');
    }
    return data;
  }

  const invoke = (async (op, input) => {
    const operation = operations[op];
    const parsed = operation.input.safeParse(input);
    if (!parsed.success) {
      const issue = parsed.error.issues[0];
      const where = issue?.path.join('.');
      throw new ApiError(400, where ? `${where}: ${issue?.message}` : (issue?.message ?? 'Bad request.'));
    }
    const url = new URL(operation.path, baseUrl);
    if (operation.method === 'GET') {
      for (const [key, value] of Object.entries(parsed.data)) url.searchParams.set(key, String(value));
      return call('GET', url);
    }
    return call('POST', url, JSON.stringify(parsed.data));
  }) as Invoke;

  return {
    invoke,
    healthy: () => call('GET', new URL('/health', baseUrl)).then(
      () => true,
      () => false,
    ),
  };
}
