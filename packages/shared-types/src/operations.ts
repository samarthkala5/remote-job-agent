// Every call the UI can make, with its input check. The BFF and the desktop shell
// both validate with these, so the two paths cannot drift.
import { z } from 'zod';
import {
  TRACKER_FIELDS,
  type Application,
  type FileRef,
  type JdResult,
  type Meta,
  type ProfileSummary,
  type RunResult,
} from './types.js';

const none = z.strictObject({});
const offlineFlag = z.union([z.boolean(), z.enum(['true', 'false']).transform((v) => v === 'true')]);
const rowId = z.string().min(1).max(40);
const values = z.partialRecord(z.enum(TRACKER_FIELDS), z.string().max(2000));

export const runInput = z.strictObject({
  kind: z.enum(['run_all', 'leads', 'email', 'github', 'research']),
  offline: z.boolean(),
  roles: z.array(z.string().max(40)).max(10).optional(),
  days: z.number().int().min(1).max(60).optional(),
});

export const jdInput = z
  .strictObject({
    url: z
      .string()
      .max(2000)
      .regex(/^(https?:\/\/.*)?$/i, 'The link must start with http:// or https://')
      .optional(),
    text: z.string().max(100_000).optional(),
  })
  .refine((v) => Boolean(v.url?.trim() || v.text?.trim()), 'Paste the job text or add a link first.');

export const operations = {
  meta: { method: 'GET', path: '/meta', input: none },
  profile: { method: 'GET', path: '/profile', input: none },
  run: { method: 'POST', path: '/run', input: runInput },
  jd: { method: 'POST', path: '/jd', input: jdInput },
  history: { method: 'GET', path: '/history', input: none },
  file: { method: 'GET', path: '/history/file', input: z.strictObject({ id: z.string().min(1).max(300) }) },
  trackerList: { method: 'GET', path: '/tracker', input: z.strictObject({ offline: offlineFlag }) },
  trackerAdd: {
    method: 'POST',
    path: '/tracker/add',
    input: z.strictObject({ offline: z.boolean(), values }),
  },
  trackerUpdate: {
    method: 'POST',
    path: '/tracker/update',
    input: z.strictObject({ offline: z.boolean(), id: rowId, values }),
  },
  trackerDelete: {
    method: 'POST',
    path: '/tracker/delete',
    input: z.strictObject({ offline: z.boolean(), id: rowId }),
  },
  trackerExport: { method: 'GET', path: '/tracker/export', input: z.strictObject({ offline: offlineFlag }) },
} as const;

export type OperationName = keyof typeof operations;

export const isOperation = (name: unknown): name is OperationName =>
  typeof name === 'string' && Object.hasOwn(operations, name);

export interface OperationOutput {
  meta: Meta;
  profile: ProfileSummary;
  run: RunResult;
  jd: JdResult;
  history: { files: FileRef[] };
  file: FileRef & { content: string };
  trackerList: { rows: Application[] };
  trackerAdd: { row: Application };
  trackerUpdate: { row: Application };
  trackerDelete: { deleted: boolean };
  trackerExport: { filename: string; content: string };
}

export type OperationInput = { [K in OperationName]: z.input<(typeof operations)[K]['input']> };

export type Invoke = <K extends OperationName>(op: K, input: OperationInput[K]) => Promise<OperationOutput[K]>;
