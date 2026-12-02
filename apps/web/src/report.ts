import { parsePedigree } from './pedigree';
import type { Pedigree } from './pedigree';

export const reportExamples = [
  {
    id: 'wallachia',
    name: 'Wallachia',
    target: 'Vlad III Țepeș',
    family: 'Two sons with different mothers are the starting point for this study.',
  },
  {
    id: 'transylvania',
    name: 'Transylvania',
    target: 'Countess Claudine Rhédey',
    family: 'The study starts with three children, then adds their father and the countess’s parents.',
  },
  {
    id: 'olt',
    name: 'Olt',
    target: 'Elena Popescu',
    family: 'An entirely fictional Romanian family built for a simulated inheritance study.',
  },
] as const;

export type ReportExample = typeof reportExamples[number];
export type ReportEditionId = 'guide' | 'technical';

export interface ReportTable {
  columns: string[];
  rows: string[][];
}

export interface ReportSection {
  id: string;
  title: string;
  paragraphs: string[];
  table?: ReportTable;
}

interface ReportEdition {
  intro: string;
  sections: ReportSection[];
}

export interface ReportComparison {
  label: string;
  scorable: number;
  accepted: number;
  correct: number;
}

interface ReportSource {
  label: string;
  url: string;
}

export interface ResearchReport {
  schema_version: 1;
  id: ReportExample['id'];
  title: string;
  subtitle: string;
  region: string;
  period: string;
  target_id: string;
  report_id: string;
  revision: string;
  scope: string;
  cohort: string;
  summary: string;
  evidence: { scorable: number; both: number; one: number; neither: number };
  model: { engine: string; threshold: number; accepted: number; correct: number };
  sections: ReportSection[];
  editions?: Record<ReportEditionId, ReportEdition>;
  comparisons: ReportComparison[];
  comparison_note?: string;
  pedigree: Pedigree;
  sources: ReportSource[];
}

function record(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error('Invalid report object');
  }
  return value as Record<string, unknown>;
}

function text(value: unknown): string {
  if (typeof value !== 'string' || !value.trim()) throw new Error('Invalid report text');
  return value;
}

function list(value: unknown): unknown[] {
  if (!Array.isArray(value)) throw new Error('Invalid report list');
  return value;
}

function count(value: unknown): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < 0) {
    throw new Error('Invalid report count');
  }
  return value;
}

function probability(value: unknown): number {
  if (typeof value !== 'number' || !Number.isFinite(value) || value < 0 || value > 1) {
    throw new Error('Invalid report threshold');
  }
  return value;
}

function parseSection(value: unknown): ReportSection {
  const section = record(value);
  const id = text(section.id);
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(id)) throw new Error('Invalid report section ID');

  let table: ReportTable | undefined;
  if (section.table !== undefined) {
    const rawTable = record(section.table);
    const columns = list(rawTable.columns).map(text);
    const rows = list(rawTable.rows).map((row) => list(row).map(text));
    if (columns.length === 0 || rows.some((row) => row.length !== columns.length)) {
      throw new Error('Invalid report table');
    }
    table = { columns, rows };
  }
  return { id, title: text(section.title), paragraphs: list(section.paragraphs).map(text), table };
}

function parseSections(value: unknown): ReportSection[] {
  const sections = list(value).map(parseSection);
  if (new Set(sections.map(({ id }) => id)).size !== sections.length) {
    throw new Error('Duplicate report section IDs');
  }
  return sections;
}

function parseEdition(value: unknown): ReportEdition {
  const edition = record(value);
  return { intro: text(edition.intro), sections: parseSections(edition.sections) };
}

function parseComparison(value: unknown): ReportComparison {
  const comparison = record(value);
  const label = text(comparison.label);
  const scorable = count(comparison.scorable);
  const accepted = count(comparison.accepted);
  const correct = count(comparison.correct);
  if (correct > accepted || accepted > scorable) throw new Error('Invalid report comparison counts');
  return { label, scorable, accepted, correct };
}

function parseSource(value: unknown): ReportSource {
  const source = record(value);
  const url = new URL(text(source.url));
  if (url.protocol !== 'https:' && url.protocol !== 'http:') throw new Error('Invalid report source URL');
  return { label: text(source.label), url: url.href };
}

function parseReport(value: unknown, id: ReportExample['id']): ResearchReport {
  const report = record(value);
  if (report.schema_version !== 1 || report.id !== id) throw new Error('Unexpected report schema or ID');

  const rawEvidence = record(report.evidence);
  const evidence = {
    scorable: count(rawEvidence.scorable),
    both: count(rawEvidence.both),
    one: count(rawEvidence.one),
    neither: count(rawEvidence.neither),
  };
  if (evidence.both + evidence.one + evidence.neither !== evidence.scorable) {
    throw new Error('Evidence counts do not add up');
  }

  const rawModel = record(report.model);
  const model = {
    engine: text(rawModel.engine),
    threshold: probability(rawModel.threshold),
    accepted: count(rawModel.accepted),
    correct: count(rawModel.correct),
  };
  if (model.correct > model.accepted || model.accepted > evidence.scorable) {
    throw new Error('Model counts exceed their denominators');
  }

  const pedigree = parsePedigree(report.pedigree);
  const targetId = text(report.target_id);
  if (!pedigree.persons.some(({ id }) => id === targetId)) throw new Error('Invalid report target');
  const sections = parseSections(report.sections);

  let editions: ResearchReport['editions'];
  if (report.editions !== undefined) {
    const rawEditions = record(report.editions);
    editions = { guide: parseEdition(rawEditions.guide), technical: parseEdition(rawEditions.technical) };
  }
  const comparisons = report.comparisons === undefined ? [] : list(report.comparisons).map(parseComparison);

  return {
    schema_version: 1,
    id,
    title: text(report.title),
    subtitle: text(report.subtitle),
    region: text(report.region),
    period: text(report.period),
    target_id: targetId,
    report_id: text(report.report_id),
    revision: text(report.revision),
    scope: text(report.scope),
    cohort: text(report.cohort),
    summary: text(report.summary),
    evidence,
    model,
    sections,
    editions,
    comparisons,
    comparison_note: report.comparison_note === undefined ? undefined : text(report.comparison_note),
    pedigree,
    sources: list(report.sources).map(parseSource),
  };
}

export async function loadReport(id: ReportExample['id'], signal: AbortSignal): Promise<ResearchReport> {
  const response = await fetch(`/reports/${id}.json`, { signal });
  if (!response.ok) throw new Error('Report request failed');
  return parseReport(await response.json(), id);
}
