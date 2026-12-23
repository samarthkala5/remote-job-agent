import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { findPython } from '@rja/bff';
import { expect, test, type Page } from '@playwright/test';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');

interface CoreRow {
  title: string;
  company: string;
  score: number;
  verdict: string;
  action: string | null;
  location: string;
  matched_skills: string[];
  missing_skills: string[];
  flags: { text: string }[];
  parts: Record<string, number>;
}

const core = JSON.parse(execFileSync(findPython(root), ['tests/parity_core.py'], { cwd: root }).toString()) as {
  leads: CoreRow[];
  email: CoreRow[];
  leads_csv: string;
};

const asCells = (row: CoreRow) => [
  String(row.score),
  row.action || row.verdict,
  row.title,
  row.company,
  row.location || 'not stated',
  row.matched_skills.join(', '),
  row.missing_skills.join(', '),
  row.flags.map((flag) => flag.text).join('; '),
];

async function tableCells(page: Page): Promise<string[][]> {
  const rows = page.getByRole('table', { name: 'Ranked jobs' }).locator('tbody tr');
  await expect(rows.first()).toBeVisible();
  return rows.evaluateAll((list) =>
    list.map((tr) => [...tr.querySelectorAll('td')].slice(0, 8).map((td) => td.textContent ?? '')),
  );
}

const offlineApp = async (page: Page) => {
  await page.goto('/');
  await page.getByLabel('Offline sample mode').check();
  await expect(page.getByText('Offline sample mode: made-up jobs')).toBeVisible();
};

const problems: string[] = [];
test.beforeEach(({ page }) => {
  problems.length = 0;
  page.on('pageerror', (error) => problems.push(error.message));
  page.on('console', (message) => message.type() === 'error' && problems.push(message.text()));
});
test.afterEach(() => {
  expect(problems).toEqual([]);
});

test('ranked leads are the same rows, in the same order, as the Python core', async ({ page }) => {
  await offlineApp(page);
  await page.getByLabel('Hide jobs to skip').uncheck();
  await page.getByRole('button', { name: 'Source leads' }).click();
  expect(await tableCells(page)).toEqual(core.leads.map(asCells));

  await page.getByLabel('Hide jobs to skip').check();
  expect(await tableCells(page)).toEqual(core.leads.filter((row) => row.verdict !== 'skip').map(asCells));
});

test('email matches are the same as the Python core', async ({ page }) => {
  await offlineApp(page);
  await page.getByLabel('Hide jobs to skip').uncheck();
  await page.getByRole('button', { name: 'Scan email' }).click();
  expect(await tableCells(page)).toEqual(core.email.map(asCells));
});

test('the why panel shows the score parts Python returned', async ({ page }) => {
  await offlineApp(page);
  await page.getByRole('button', { name: 'Source leads' }).click();
  const top = core.leads[0]!;
  await page.getByRole('button', { name: top.title, exact: true }).click();
  const why = page.getByRole('complementary', { name: 'Why this score' });
  await expect(why).toContainText(`${top.score}/100`);
  for (const [part, value] of Object.entries(top.parts)) {
    await expect(why.locator('.parts li', { hasText: new RegExp(part, 'i') })).toContainText(value.toFixed(2));
  }
  for (const skill of top.matched_skills) await expect(why).toContainText(`${skill}:`);
});

test('a lead goes into the tracker, can be edited and exported', async ({ page }) => {
  await offlineApp(page);
  await page.getByRole('button', { name: 'Source leads' }).click();
  const top = core.leads[0]!;
  await page.getByRole('button', { name: top.title, exact: true }).click();
  await page.getByRole('button', { name: 'Add to tracker' }).click();
  await expect(page.getByText(`Added ${top.title} to the tracker.`)).toBeVisible();

  await page.getByRole('button', { name: 'Tracker', exact: true }).click();
  const table = page.getByRole('table', { name: 'Applications' });
  await expect(table).toContainText(top.company);
  await page.getByLabel(`Status for ${top.company}`).selectOption('applied');
  await page.getByLabel(`next step for ${top.company}`).fill('=call on Monday');
  await page.getByLabel(`next step for ${top.company}`).blur();
  await expect(page.getByLabel(`next step for ${top.company}`)).toHaveValue('=call on Monday');

  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export CSV' }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe('tracker_offline.csv');
  const csv = readFileSync(await file.path(), 'utf8');
  expect(csv).toContain('applied');
  expect(csv).toContain("'=call on Monday"); // cannot run as a spreadsheet formula
});

test('run all builds packages that history and downloads can open', async ({ page }) => {
  await offlineApp(page);
  await page.getByRole('button', { name: 'Run all' }).click();
  await expect(page.getByText('Run all: done')).toBeVisible();
  await expect(page.getByText('Job packages: 5')).toBeVisible();

  await page.getByRole('button', { name: 'History' }).click();
  const summary = page.getByRole('listitem').filter({ hasText: /run_summary_\d+_offline\.md/ });
  await summary.getByRole('button', { name: 'View' }).click();
  await expect(page.locator('pre.doc').last()).toContainText('Nothing was sent or applied to.');

  const leads = page.getByRole('listitem').filter({ hasText: /^leads_\d+_offline\.csv/ });
  const download = page.waitForEvent('download');
  await leads.getByRole('button', { name: 'Download' }).click();
  const saved = readFileSync(await (await download).path(), 'utf8');
  expect(saved).toBe(core.leads_csv);
});

test('check one job, GitHub audit, research and profile', async ({ page }) => {
  await offlineApp(page);
  for (const name of ['Audit GitHub', 'Research playbook']) {
    await page.getByRole('button', { name }).click();
    await expect(page.getByText(`${name}: done`)).toBeVisible();
    await expect(page.locator('pre.doc')).toContainText('Sample data.');
  }

  await page.getByRole('button', { name: 'Check one job' }).click();
  await page.getByRole('button', { name: 'Optimize for this job' }).click();
  await expect(page.getByRole('alert')).toHaveText('Paste the job text or add a link first.');
  await page.getByLabel('Job description').fill(readFileSync(path.join(root, 'tests/fixtures/jd.txt'), 'utf8'));
  await page.getByRole('button', { name: 'Optimize for this job' }).click();
  await expect(page.getByText('Fit report', { exact: true })).toBeVisible();
  await expect(page.getByRole('complementary', { name: 'Why this score' })).toContainText('Sample Supply Co');

  await page.getByRole('button', { name: 'Profile' }).click();
  await expect(page.getByText('Fill these in data/profile.json')).toBeVisible();
});

test('real email scan without a login explains what to do', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Scan email' }).click();
  await expect(page.getByRole('alert')).toContainText('Email is not set up.');
  problems.splice(0, problems.length, ...problems.filter((text) => !text.includes('422')));
});
