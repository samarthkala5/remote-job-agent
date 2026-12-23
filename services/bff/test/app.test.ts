import { createServer, type Server } from 'node:http';
import type { AddressInfo } from 'node:net';
import request from 'supertest';
import { afterAll, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import { createApp, createClient } from '../src/index.js';

const TOKEN = 'test-token-0123456789';
let upstream: Server;
let seen: { method?: string; url?: string; auth?: string; body: string }[] = [];
let answer = { status: 200, body: JSON.stringify({ ok: true }) };
let app: ReturnType<typeof createApp>;

beforeAll(async () => {
  upstream = createServer((req, res) => {
    let body = '';
    req.on('data', (c) => (body += c));
    req.on('end', () => {
      seen.push({ method: req.method, url: req.url, auth: req.headers.authorization, body });
      res.writeHead(answer.status, { 'Content-Type': 'application/json' }).end(answer.body);
    });
  });
  await new Promise<void>((done) => upstream.listen(0, '127.0.0.1', done));
  const baseUrl = `http://127.0.0.1:${(upstream.address() as AddressInfo).port}`;
  app = createApp({ client: createClient({ baseUrl, token: TOKEN }) });
});
afterAll(() => new Promise<void>((done) => void upstream.close(() => done())));
beforeEach(() => {
  seen = [];
  answer = { status: 200, body: JSON.stringify({ ok: true }) };
});

describe('BFF', () => {
  it('reports health', async () => {
    await request(app).get('/health').expect(200, { status: 'ok' });
  });

  it('forwards a valid call with the token, which the caller never needs', async () => {
    await request(app).post('/api/run').send({ kind: 'leads', offline: true }).expect(200, { ok: true });
    expect(seen).toEqual([
      { method: 'POST', url: '/run', auth: `Bearer ${TOKEN}`, body: '{"kind":"leads","offline":true}' },
    ]);
  });

  it('turns a query into the upstream query', async () => {
    await request(app).get('/api/history/file').query({ id: 'out/a b.md' }).expect(200);
    expect(seen[0]?.url).toBe('/history/file?id=out%2Fa+b.md');
  });

  it('stops bad input before it reaches Python', async () => {
    await request(app).post('/api/run').send({ kind: 'send', offline: true }).expect(400);
    await request(app).get('/api/tracker').expect(400);
    await request(app).post('/api/jd').send({ url: 'file:///etc/passwd' }).expect(400);
    expect(seen).toEqual([]);
  });

  it('refuses other hosts, other origins, forms and large bodies', async () => {
    await request(app).get('/api/meta').set('Host', 'evil.example.com').expect(403);
    await request(app).post('/api/run').set('Origin', 'https://evil.example.com').send({}).expect(403);
    await request(app).post('/api/run').type('form').send('kind=leads').expect(415);
    await request(app).post('/api/jd').send({ text: 'x'.repeat(300_000) }).expect(413);
    await request(app).post('/api/jd').set('Content-Type', 'application/json').send('{bad').expect(400);
    expect(seen).toEqual([]);
  });

  it('sends security headers and no server banner', async () => {
    const res = await request(app).get('/api/meta');
    expect(res.headers['content-security-policy']).toContain("default-src 'none'");
    expect(res.headers['cache-control']).toBe('no-store');
    expect(res.headers['x-powered-by']).toBeUndefined();
  });

  it('passes on the message Python wrote, and nothing else', async () => {
    answer = { status: 422, body: JSON.stringify({ error: 'Email is not set up.', trace: 'x' }) };
    await request(app).get('/api/meta').expect(422, { error: 'Email is not set up.' });
    answer = { status: 200, body: '<html>Traceback' };
    await request(app).get('/api/meta').expect(502, { error: 'The Python agent sent an unreadable answer.' });
  });

  it('says so when Python is down', async () => {
    const down = createApp({ client: createClient({ baseUrl: 'http://127.0.0.1:1', token: TOKEN }) });
    await request(down).get('/health').expect(503);
    await request(down).get('/api/meta').expect(502, { error: 'The Python agent is not answering.' });
  });

  it('answers 404 in JSON for unknown API paths', async () => {
    await request(app).get('/api/send-email').expect(404, { error: 'No such operation.' });
  });
});
