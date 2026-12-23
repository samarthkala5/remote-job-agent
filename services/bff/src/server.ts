// Entry point: npm start. Starts Python, then serves the API and the built UI on 127.0.0.1.
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp } from './app.js';
import { createClient } from './client.js';
import { startPythonApi } from './python.js';

const root = process.env.RJA_ROOT ?? path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const port = Number(process.env.BFF_PORT ?? 4300);
const host = process.env.BFF_HOST ?? '127.0.0.1';
const dist = path.join(root, 'frontend-react', 'dist');

const python = await startPythonApi(root).catch((error: unknown) => {
  console.error(error instanceof Error ? error.message : error);
  process.exit(1);
});
const app = createApp({
  client: createClient(python),
  staticDir: existsSync(dist) ? dist : undefined,
  allowedHosts: process.env.RJA_ALLOWED_HOSTS?.split(',').filter(Boolean),
});

const server = app.listen(port, host, (error?: Error) => {
  if (error) {
    console.error(`Could not listen on port ${port}. Set BFF_PORT to another number.`);
    void python.stop().then(() => process.exit(1));
    return;
  }
  console.log(`Remote job agent on http://${host === '0.0.0.0' ? '127.0.0.1' : host}:${port}`);
});

for (const signal of ['SIGINT', 'SIGTERM'] as const) {
  process.once(signal, () => {
    server.close();
    server.closeAllConnections();
    void python.stop().then(() => process.exit(0));
  });
}
