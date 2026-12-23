// The rules the window lives by, kept apart from Electron so they can be unit tested.
import path from 'node:path';

export const ORIGIN = 'app://ui';

/** The page gets no network at all. It reaches the agent only through IPC. */
export const CSP = [
  "default-src 'none'",
  "script-src 'self'",
  "style-src 'self'",
  "img-src 'self' data:",
  "connect-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
  "frame-ancestors 'none'",
].join('; ');

const TYPES: Record<string, string> = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
};

export const contentType = (file: string): string => TYPES[path.extname(file)] ?? 'application/octet-stream';

/** The file under the built UI for an app:// address, or null if it points anywhere else. */
export function resolveAsset(dist: string, url: string): string | null {
  try {
    const { protocol, host, pathname } = new URL(url);
    if (`${protocol}//${host}` !== ORIGIN) return null;
    const relative = decodeURIComponent(pathname).replace(/^\/+/, '') || 'index.html';
    const file = path.resolve(dist, relative);
    return file.startsWith(path.resolve(dist) + path.sep) && !relative.includes('\0') ? file : null;
  } catch {
    return null;
  }
}

export const isAppUrl = (url: string | undefined): boolean => url?.startsWith(`${ORIGIN}/`) ?? false;

/** Only ordinary web links may leave the app, and only after the person says yes. */
export function webLink(url: string): string | null {
  try {
    const parsed = new URL(url);
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? parsed.href : null;
  } catch {
    return null;
  }
}
