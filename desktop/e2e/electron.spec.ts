// Starts the real desktop app with the real Python agent, in offline sample mode.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { findPython } from '@rja/bff';
import { _electron, expect, test, type ElectronApplication, type Page } from '@playwright/test';

declare global {
  interface Window {
    rja?: { invoke: (operation: string, input: unknown) => Promise<{ ok: boolean; error?: string }> };
  }
}

const desktop = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const root = path.resolve(desktop, '..');
const data = mkdtempSync(path.join(tmpdir(), 'rja-desktop-'));

let app: ElectronApplication;
let page: Page;
const problems: string[] = [];

test.describe.configure({ mode: 'serial' });

test.beforeAll(async () => {
  app = await _electron.launch({
    args: [desktop, `--user-data-dir=${path.join(data, 'profile')}`],
    env: { ...(process.env as Record<string, string>), RJA_DATA_DIR: data },
  });
  page = await app.firstWindow();
  page.on('pageerror', (error) => problems.push(error.message));
});

test.afterAll(async () => {
  await app?.close();
});

test('launches the React UI with secure window settings', async () => {
  await expect(page.getByRole('heading', { name: 'Remote Job Agent' })).toBeVisible();
  expect(page.url()).toBe('app://ui/index.html');
  const preferences = await app.evaluate(({ BrowserWindow }) => {
    // Not in Electron's type definitions, but present at run time.
    const contents = BrowserWindow.getAllWindows()[0]!.webContents as unknown as {
      getLastWebPreferences: () => Record<string, unknown>;
    };
    const prefs = contents.getLastWebPreferences();
    return { isolation: prefs.contextIsolation, sandbox: prefs.sandbox, node: prefs.nodeIntegration };
  });
  expect(preferences).toEqual({ isolation: true, sandbox: true, node: false });
  const exposed = await page.evaluate(() => ({
    require: typeof (window as { require?: unknown }).require,
    process: typeof (window as { process?: unknown }).process,
    bridge: Object.keys(window.rja ?? {}),
  }));
  expect(exposed).toEqual({ require: 'undefined', process: 'undefined', bridge: ['invoke'] });
});

test('IPC accepts known operations and refuses the rest', async () => {
  const replies = await page.evaluate(async () => {
    const call = (operation: string, input: unknown) => window.rja!.invoke(operation, input);
    return {
      meta: await call('meta', {}),
      unknown: await call('sendEmail', {}),
      prototype: await call('toString', {}),
      invalid: await call('run', { kind: 'leads', offline: 'yes' }),
    };
  });
  expect(replies.meta.ok).toBe(true);
  expect(replies.unknown).toEqual({ ok: false, error: 'Not allowed.' });
  expect(replies.prototype).toEqual({ ok: false, error: 'Not allowed.' });
  expect(replies.invalid.ok).toBe(false);
});

test('one offline run from start to finish', async () => {
  await page.getByLabel('Offline sample mode').check();
  await page.getByRole('button', { name: 'Run all' }).click();
  await expect(page.getByText('Run all: done')).toBeVisible();
  await expect(page.getByText('Job packages: 5')).toBeVisible();

  const core = JSON.parse(execFileSync(findPython(root), ['tests/parity_core.py'], { cwd: root }).toString()) as {
    leads: { title: string; score: number; verdict: string }[];
  };
  const rows = await page
    .getByRole('table', { name: 'Ranked jobs' })
    .locator('tbody tr')
    .evaluateAll((list) => list.map((tr) => [...tr.querySelectorAll('td')].slice(0, 3).map((td) => td.textContent)));
  expect(rows).toEqual(
    core.leads.filter((l) => l.verdict !== 'skip').map((l) => [String(l.score), l.verdict, l.title]),
  );

  // Export goes through a normal download; send it to a file instead of a save dialog.
  const saved = path.join(data, 'export.csv');
  await app.evaluate(({ session }, target) => {
    session.defaultSession.once('will-download', (_event, item) => item.setSavePath(target));
  }, saved);
  await page.getByRole('button', { name: core.leads[0]!.title, exact: true }).click();
  await page.getByRole('button', { name: 'Add to tracker' }).click();
  await page.getByRole('button', { name: 'Tracker', exact: true }).click();
  await page.getByRole('button', { name: 'Export CSV' }).click();
  await expect.poll(() => existsSync(saved) && readFileSync(saved, 'utf8')).toContain(core.leads[0]!.title);
  expect(problems).toEqual([]);
});

test('the page has no network and cannot navigate away', async () => {
  const reached = await page.evaluate(() =>
    fetch('http://127.0.0.1:1/health').then(
      () => 'reached',
      () => 'blocked',
    ),
  );
  expect(reached).toBe('blocked');
  // Record what the app asks before opening a link, and answer "Cancel".
  await app.evaluate(({ dialog }) => {
    const asked: string[] = [];
    (globalThis as { asked?: string[] }).asked = asked;
    dialog.showMessageBox = (async (_window: unknown, options: { detail: string }) => {
      asked.push(options.detail);
      return { response: 1, checkboxChecked: false };
    }) as typeof dialog.showMessageBox;
  });
  await page.evaluate(() => {
    window.location.href = 'https://example.com/';
    window.open('https://jobs.example.com/1');
    window.open('file:///etc/passwd');
  });
  await expect
    .poll(() => app.evaluate(() => (globalThis as { asked?: string[] }).asked))
    .toEqual(['https://jobs.example.com/1']);
  expect(page.url()).toBe('app://ui/index.html');
  expect(app.windows()).toHaveLength(1);
  // Nothing is left loading and the app still works. This reads the page directly, because
  // Playwright's locators would keep waiting for the navigation that was cancelled.
  expect(await app.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0]!.webContents.isLoading())).toBe(false);
  await page.evaluate(() => [...document.querySelectorAll('button')].find((b) => b.textContent === 'Profile')!.click());
  await expect
    .poll(() => page.evaluate(() => document.body.innerText))
    .toContain('Fill these in data/profile.json');
});

test('closing the app stops the Python process', async () => {
  test.skip(process.platform === 'win32', 'uses ps');
  const parent = app.process().pid!;
  const children = execFileSync('ps', ['-A', '-o', 'pid=,ppid=,args=']).toString().split('\n');
  const python = children
    .map((line) => line.trim().split(/\s+/))
    .filter(([, ppid, ...args]) => Number(ppid) === parent && args.join(' ').includes('api.server'))
    .map(([pid]) => Number(pid));
  expect(python).toHaveLength(1);
  await app.close();
  await expect
    .poll(() => {
      try {
        process.kill(python[0]!, 0);
        return 'running';
      } catch {
        return 'stopped';
      }
    })
    .toBe('stopped');
});
