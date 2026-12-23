import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { TRACKER_FIELDS, isOperation, operations } from '../src/index.js';

describe('input checks', () => {
  it('accepts a normal run and refuses unknown fields and ranges', () => {
    const run = operations.run.input;
    expect(run.safeParse({ kind: 'leads', offline: true }).success).toBe(true);
    for (const bad of [
      { kind: 'send_email', offline: true },
      { kind: 'leads', offline: 'yes' },
      { kind: 'email', offline: true, days: 0 },
      { kind: 'leads', offline: true, apply: true },
    ]) {
      expect(run.safeParse(bad).success).toBe(false);
    }
  });

  it('needs job text or an http link', () => {
    const jd = operations.jd.input;
    expect(jd.safeParse({ text: 'Developer at Sample' }).success).toBe(true);
    expect(jd.safeParse({ url: 'https://jobs.example.com/1' }).success).toBe(true);
    expect(jd.safeParse({ url: 'file:///etc/passwd' }).success).toBe(false);
    expect(jd.safeParse({ text: '   ' }).success).toBe(false);
  });

  it('reads the offline flag from a query string', () => {
    expect(operations.trackerList.input.parse({ offline: 'false' })).toEqual({ offline: false });
    expect(operations.trackerList.input.safeParse({}).success).toBe(false);
  });

  it('knows only its own operation names', () => {
    expect(isOperation('run')).toBe(true);
    expect(isOperation('toString')).toBe(false);
  });

  it('lists the same tracker fields as the Python module', () => {
    const python = readFileSync(new URL('../../../shared/tracker.py', import.meta.url), 'utf8');
    const block = python.split('FIELDS = {')[1]!.split('}')[0]!;
    const keys = [...block.matchAll(/"(\w+)":/g)].map((m) => m[1]);
    expect(keys).toEqual(['id', ...TRACKER_FIELDS]);
  });
});
