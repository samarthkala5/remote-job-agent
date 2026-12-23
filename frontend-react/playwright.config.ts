// End to end: the built UI, the BFF and the real Python agent, in offline sample mode.
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { defineConfig } from '@playwright/test';

// Results go to a fresh folder so a test run never touches data/.
process.env.RJA_E2E_DATA ??= mkdtempSync(path.join(tmpdir(), 'rja-e2e-'));
const port = 4340;

export default defineConfig({
  testDir: 'e2e',
  workers: 1,
  timeout: 60_000,
  reporter: 'list',
  use: { baseURL: `http://127.0.0.1:${port}` },
  webServer: {
    command: 'node ../services/bff/dist/server.js',
    url: `http://127.0.0.1:${port}/health`,
    env: { BFF_PORT: String(port), RJA_DATA_DIR: process.env.RJA_E2E_DATA },
    reuseExistingServer: false,
  },
});
