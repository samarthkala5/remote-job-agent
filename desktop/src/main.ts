// Desktop shell: starts the Python agent, shows the React UI and passes calls between them.
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ApiError, createClient, startPythonApi, type PythonApi, type PythonClient } from '@rja/bff';
import { isOperation } from '@rja/shared-types';
import { app, BrowserWindow, dialog, ipcMain, protocol, session, shell } from 'electron';
import { contentType, CSP, isAppUrl, ORIGIN, resolveAsset, webLink } from './security.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = process.env.RJA_ROOT ?? path.resolve(here, '../..');
const dist = path.join(root, 'frontend-react', 'dist');

let python: PythonApi | undefined;

protocol.registerSchemesAsPrivileged([{ scheme: 'app', privileges: { standard: true, secure: true } }]);
app.enableSandbox();

async function serve(request: Request): Promise<Response> {
  const file = resolveAsset(dist, request.url);
  const body = file && (await readFile(file).catch(() => null));
  if (!file || !body) return new Response('Not found', { status: 404 });
  return new Response(new Uint8Array(body), {
    headers: { 'Content-Type': contentType(file), 'Content-Security-Policy': CSP, 'X-Content-Type-Options': 'nosniff' },
  });
}

function handleCalls(client: PythonClient): void {
  ipcMain.handle('rja:invoke', async (event, operation: unknown, input: unknown) => {
    if (!isAppUrl(event.senderFrame?.url) || !isOperation(operation)) return { ok: false, error: 'Not allowed.' };
    try {
      return { ok: true, data: await client.invoke(operation, input as never) };
    } catch (error) {
      return { ok: false, error: error instanceof ApiError ? error.message : 'Something went wrong.' };
    }
  });
}

async function openOutside(window: BrowserWindow, url: string): Promise<void> {
  const link = webLink(url);
  if (!link) return;
  const { response } = await dialog.showMessageBox(window, {
    type: 'question',
    message: 'Open this link in your browser?',
    detail: link,
    buttons: ['Open', 'Cancel'],
    defaultId: 1,
    cancelId: 1,
  });
  if (response === 0) await shell.openExternal(link);
}

function createWindow(): void {
  const window = new BrowserWindow({
    width: 1280,
    height: 860,
    title: 'Remote Job Agent',
    webPreferences: {
      preload: path.join(here, 'preload.cjs'),
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      webviewTag: false,
      spellcheck: false, // the spell checker would download dictionaries
    },
  });
  window.webContents.on('will-navigate', (event) => event.preventDefault());
  window.webContents.on('will-attach-webview', (event) => event.preventDefault());
  window.webContents.setWindowOpenHandler(({ url }) => {
    void openOutside(window, url);
    return { action: 'deny' };
  });
  void window.loadURL(`${ORIGIN}/index.html`);
}

app.whenReady().then(async () => {
  try {
    python = await startPythonApi(root);
  } catch (error) {
    dialog.showErrorBox('Remote Job Agent', error instanceof Error ? error.message : String(error));
    app.exit(1);
    return;
  }
  session.defaultSession.setPermissionRequestHandler((_contents, _permission, decide) => decide(false));
  session.defaultSession.setPermissionCheckHandler(() => false);
  protocol.handle('app', serve);
  handleCalls(createClient(python));
  createWindow();
});

// One window, one Python process: closing the window ends both, on macOS too.
app.on('window-all-closed', () => app.quit());
app.on('will-quit', (event) => {
  if (!python) return;
  event.preventDefault();
  const stopping = python;
  python = undefined;
  void stopping.stop().finally(() => app.quit());
});
