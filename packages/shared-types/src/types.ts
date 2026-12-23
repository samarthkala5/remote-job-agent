// Shapes returned by the Python adapter (api/views.py). Python is the source of truth.

export type Tier = 'apply' | 'ask first' | 'low fit' | 'skip';

export interface Job {
  title: string;
  company: string;
  location: string;
  url: string;
  source: string;
}

export interface ScorePart {
  part: 'skills' | 'meaning' | 'experience' | 'title';
  value: number;
  weight: number;
}

export type ScoreBreakdown = ScorePart[];

export interface Flag {
  level: 'block' | 'ask';
  code: string;
  text: string;
}

export interface Proof {
  skill: string;
  fact: string | null;
  org: string | null;
}

export interface Contact {
  name: string;
  role: string;
  value: string;
  source_url: string;
  confidence: string;
}

export interface Lead extends Job {
  kind: string | null;
  action: string | null;
  score: number;
  verdict: Tier;
  lane: string;
  lane_label: string;
  semantic: string;
  breakdown: ScoreBreakdown;
  breakdown_text: string;
  matched_skills: string[];
  missing_skills: string[];
  flags: Flag[];
  proof: Proof[];
  contact: Contact | null;
  excerpt: string;
}

export interface FileRef {
  id: string;
  name: string;
  folder: string;
  size: number;
  modified: string;
  sample: boolean;
}

export type RunKind = 'run_all' | 'leads' | 'email' | 'github' | 'research';

export interface RunResult {
  kind: RunKind;
  offline: boolean;
  leads: Lead[];
  sources: Record<string, string>;
  notes: string[];
  files: FileRef[];
  packages: FileRef[];
  document: string | null;
  scanned: number | null;
}

export interface JdResult {
  job: Lead;
  documents: { label: string; file: FileRef; content: string }[];
}

export const TRACKER_FIELDS = [
  'date',
  'company',
  'role',
  'link',
  'source',
  'hires_in_india',
  'contact',
  'contact_link',
  'message_version',
  'resume_version',
  'status',
  'follow_up_1',
  'follow_up_2',
  'reply',
  'next_step',
  'notes',
] as const;

export type TrackerField = (typeof TRACKER_FIELDS)[number];

/** One row of the application tracker. */
export type Application = { id: string } & Record<TrackerField, string>;

export interface Meta {
  roles: { id: string; label: string }[];
  default_days: number;
  email_configured: boolean;
  github_token_configured: boolean;
  tracker_statuses: string[];
}

export interface ProfileSummary {
  name: string;
  location: string;
  years_experience: number;
  availability: Record<string, string>;
  unverified: string[];
  education: { school: string; degree: string; dates: string; grade: string }[];
  skills: string[];
  facts: { id: string; org: string; text: string }[];
  lanes: { id: string; label: string; headline: string }[];
}
