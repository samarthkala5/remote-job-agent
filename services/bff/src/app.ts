// The web server: checks requests, forwards them to Python and serves the built UI.
// It holds no business logic.
import express, { type ErrorRequestHandler, type Express, type RequestHandler } from 'express';
import { operations, type OperationName } from '@rja/shared-types';
import { ApiError, type PythonClient } from './client.js';

export const CSP = [
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data:",
  "connect-src 'self'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join('; ');

export interface AppOptions {
  client: PythonClient;
  /** Folder with the built React app. */
  staticDir?: string;
  /** Host names the browser may use. Anything else is refused (DNS rebinding). */
  allowedHosts?: string[];
}

export function createApp({ client, staticDir, allowedHosts = [] }: AppOptions): Express {
  const app = express();
  const hosts = new Set(['127.0.0.1', 'localhost', '[::1]', ...allowedHosts]);
  app.disable('x-powered-by');

  const guard: RequestHandler = (req, res, next) => {
    const host = req.headers.host ?? '';
    if (!hosts.has(host.replace(/:\d+$/, ''))) {
      res.status(403).json({ error: 'Unknown host name.' });
      return;
    }
    res.set({
      'Content-Security-Policy': CSP,
      'X-Content-Type-Options': 'nosniff',
      'Referrer-Policy': 'no-referrer',
      'Cross-Origin-Resource-Policy': 'same-origin',
    });
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      const origin = req.headers.origin;
      if (origin !== undefined && origin !== `http://${host}`) {
        res.status(403).json({ error: 'Requests from other sites are refused.' });
        return;
      }
      // Forms on other sites cannot send this type without a preflight.
      if (!req.is('application/json')) {
        res.status(415).json({ error: 'Send JSON.' });
        return;
      }
    }
    next();
  };
  app.use(guard);
  app.use(express.json({ limit: '200kb' }));

  app.get('/health', async (_req, res) => {
    const python = await client.healthy();
    res.status(python ? 200 : 503).json({ status: python ? 'ok' : 'python is down' });
  });

  const api = express.Router();
  api.use((_req, res, next) => {
    res.set('Cache-Control', 'no-store');
    next();
  });
  for (const [name, { method, path }] of Object.entries(operations)) {
    const handler: RequestHandler = async (req, res) => {
      const input = method === 'GET' ? { ...req.query } : (req.body as unknown);
      res.json(await client.invoke(name as OperationName, input as never));
    };
    api[method === 'GET' ? 'get' : 'post'](path, handler);
  }
  api.use((_req, res) => {
    res.status(404).json({ error: 'No such operation.' });
  });
  app.use('/api', api);

  if (staticDir) app.use(express.static(staticDir));

  const onError: ErrorRequestHandler = (error: unknown, _req, res, _next) => {
    if (error instanceof ApiError) {
      res.status(error.status).json({ error: error.message });
      return;
    }
    const status = (error as { status?: number }).status;
    if (status === 413) res.status(413).json({ error: 'That request is too large.' });
    else if (status === 400) res.status(400).json({ error: 'The request is not valid JSON.' });
    else res.status(500).json({ error: 'Something went wrong.' });
  };
  app.use(onError);
  return app;
}
