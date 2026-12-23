// Starts the Python adapter as a child process with a fresh token.
import { spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { createInterface } from 'node:readline';

export interface PythonApi {
  baseUrl: string;
  token: string;
  pid: number;
  stop: () => Promise<void>;
}

export function findPython(root: string): string {
  if (process.env.RJA_PYTHON) return process.env.RJA_PYTHON;
  const windows = process.platform === 'win32';
  const venv = path.join(root, '.venv', windows ? 'Scripts/python.exe' : 'bin/python');
  return existsSync(venv) ? venv : windows ? 'python' : 'python3';
}

export function startPythonApi(root: string, env: NodeJS.ProcessEnv = process.env): Promise<PythonApi> {
  const token = randomBytes(32).toString('hex');
  const child = spawn(findPython(root), ['-m', 'api.server'], {
    cwd: root,
    // The child stops when this pipe closes, so a killed parent leaves nothing behind.
    env: { ...env, RJA_API_TOKEN: token, RJA_API_PORT: '0', RJA_EXIT_WITH_PARENT: '1' },
    stdio: ['pipe', 'pipe', 'pipe'],
    windowsHide: true,
  });
  const exited = new Promise<void>((resolve) => child.once('close', () => resolve()));
  let lastError = '';
  child.stderr.on('data', (chunk: Buffer) => {
    lastError = chunk.toString().trim().split('\n').at(-1) ?? '';
    process.stderr.write(chunk);
  });

  const stop = async (): Promise<void> => {
    if (child.exitCode !== null || child.signalCode !== null) return;
    child.stdin.end();
    const timer = setTimeout(() => child.kill(), 3000);
    await exited;
    clearTimeout(timer);
  };

  return new Promise((resolve, reject) => {
    const fail = (why: string) => {
      clearTimeout(timer);
      child.kill();
      reject(new Error(`Could not start the Python agent. ${why}`.trim()));
    };
    const timer = setTimeout(() => fail('It did not answer in 60 seconds.'), 60_000);
    child.once('error', () => fail('Python was not found. Run ./run_local.sh once to set it up.'));
    child.once('exit', () => fail(lastError));
    createInterface({ input: child.stdout }).once('line', (line) => {
      try {
        const { port } = JSON.parse(line) as { port: number };
        clearTimeout(timer);
        child.removeAllListeners('exit');
        resolve({ baseUrl: `http://127.0.0.1:${port}`, token, pid: child.pid!, stop });
      } catch {
        fail('It printed something unexpected.');
      }
    });
  });
}
