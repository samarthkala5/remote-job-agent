// The same sample input through the Python core directly and through BFF + adapter
// must give the same output. Needs the Python requirements installed.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import type { Application, FileRef, Lead, Meta, ProfileSummary, RunResult } from '@rja/shared-types';
import { TRACKER_FIELDS } from '@rja/shared-types';
import request from 'supertest';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { createApp, createClient, findPython, startPythonApi, type PythonApi } from '../src/index.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const data = mkdtempSync(path.join(tmpdir(), 'rja-parity-'));

interface CoreRow {
  title: string;
  company: string;
  score: number;
  verdict: string;
  action: string | null;
  location: string;
  contact: string | null;
  matched_skills: string[];
  missing_skills: string[];
  flags: unknown[];
  parts: Record<string, number>;
}

let core: {
  leads: CoreRow[];
  email: CoreRow[];
  jd: CoreRow;
  jd_documents: string[];
  leads_csv: string;
  email_csv: string;
};
let python: PythonApi;
let app: ReturnType<typeof createApp>;

beforeAll(async () => {
  core = JSON.parse(execFileSync(findPython(root), ['tests/parity_core.py'], { cwd: root }).toString());
  python = await startPythonApi(root, { ...process.env, RJA_DATA_DIR: data, IMAP_PASS: '', GITHUB_TOKEN: '' });
  app = createApp({ client: createClient(python) });
}, 120_000);

afterAll(async () => {
  await python?.stop();
  rmSync(data, { recursive: true, force: true });
});

const asCore = (lead: Lead): CoreRow => ({
  title: lead.title,
  company: lead.company,
  score: lead.score,
  verdict: lead.verdict,
  action: lead.action,
  location: lead.location,
  contact: lead.contact?.value ?? null,
  matched_skills: lead.matched_skills,
  missing_skills: lead.missing_skills,
  flags: lead.flags,
  parts: Object.fromEntries(lead.breakdown.map((part) => [part.part, part.value])),
});

async function run(kind: string): Promise<RunResult> {
  const res = await request(app).post('/api/run').send({ kind, offline: true }).expect(200);
  return res.body as RunResult;
}

async function content(file: FileRef): Promise<string> {
  const res = await request(app).get('/api/history/file').query({ id: file.id }).expect(200);
  return (res.body as { content: string }).content;
}

// Listing every key with `satisfies` makes the compiler check the list against the
// TypeScript type, and the tests check it against what Python really sends.
const keys = <T>(record: Record<keyof T, true>) => Object.keys(record).sort();

const LEAD = keys<Lead>({
  title: true, company: true, location: true, url: true, source: true, kind: true, action: true,
  score: true, verdict: true, lane: true, lane_label: true, semantic: true, breakdown: true,
  breakdown_text: true, matched_skills: true, missing_skills: true, flags: true, proof: true,
  contact: true, excerpt: true,
});
const RUN = keys<RunResult>({
  kind: true, offline: true, leads: true, sources: true, notes: true, files: true, packages: true,
  document: true, scanned: true,
});
const FILE = keys<FileRef>({ id: true, name: true, folder: true, size: true, modified: true, sample: true });

describe('parity with the Python core', () => {
  it('source leads: same rows, order and CSV bytes', async () => {
    const result = await run('leads');
    expect(result.leads.map(asCore)).toEqual(core.leads);
    expect(await content(result.files[0]!)).toBe(core.leads_csv);
  });

  it('scan email: same rows and CSV bytes', async () => {
    const result = await run('email');
    expect(result.leads.map(asCore)).toEqual(core.email);
    expect(await content(result.files[0]!)).toBe(core.email_csv);
  });

  it('run all: same leads and the expected packages', async () => {
    const result = await run('run_all');
    expect(result.leads.map(asCore)).toEqual(core.leads);
    expect(result.packages).toHaveLength(5);
  });

  it('check one job: same score and documents', async () => {
    const text = readFileSync(path.join(root, 'tests/fixtures/jd.txt'), 'utf8');
    const res = await request(app).post('/api/jd').send({ text }).expect(200);
    const body = res.body as { job: Lead; documents: { content: string }[] };
    expect({ ...asCore(body.job), contact: null }).toEqual({ ...core.jd, contact: null });
    expect(body.documents.map((d) => d.content)).toEqual(core.jd_documents);
  });
});

describe('contract between Python and the TypeScript types', () => {
  it('run results, leads and files have exactly the declared keys', async () => {
    const result = await run('run_all');
    expect(Object.keys(result).sort()).toEqual(RUN);
    expect(Object.keys(result.leads[0]!).sort()).toEqual(LEAD);
    expect(Object.keys(result.packages[0]!).sort()).toEqual(FILE);
  });

  it('meta and profile have exactly the declared keys', async () => {
    const meta = (await request(app).get('/api/meta').expect(200)).body as Meta;
    expect(Object.keys(meta).sort()).toEqual(
      keys<Meta>({
        roles: true, default_days: true, email_configured: true, github_token_configured: true,
        tracker_statuses: true,
      }),
    );
    const profile = (await request(app).get('/api/profile').expect(200)).body as ProfileSummary;
    expect(Object.keys(profile).sort()).toEqual(
      keys<ProfileSummary>({
        name: true, location: true, years_experience: true, availability: true, unverified: true,
        education: true, skills: true, facts: true, lanes: true,
      }),
    );
  });

  it('a tracker row has the declared fields', async () => {
    const res = await request(app)
      .post('/api/tracker/add')
      .send({ offline: true, values: { company: 'Sample Co', role: 'Developer' } })
      .expect(200);
    const row = (res.body as { row: Application }).row;
    expect(Object.keys(row).sort()).toEqual(['id', ...TRACKER_FIELDS].sort());
  });

  it('a Python refusal comes through as a message', async () => {
    const res = await request(app).post('/api/run').send({ kind: 'email', offline: false }).expect(422);
    expect((res.body as { error: string }).error).toContain('IMAP_HOST');
  });
});
