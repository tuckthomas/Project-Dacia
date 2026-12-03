import type { ReportExample } from './report';

export type FamilyId = ReportExample['id'];
export type ReconstructionMethod = 'mendelian' | 'alphapeel-linked';

const statuses = ['queued', 'running', 'succeeded', 'failed', 'cancelled'] as const;
type Status = typeof statuses[number];

export const callStates = ['two_copy', 'one_copy', 'unresolved', 'conflict'] as const;
export type CallState = typeof callStates[number];

export type ReconstructionSummary = Record<CallState, number> & { total: number };

export interface ReconstructionJob {
  id: string;
  family: FamilyId;
  method: ReconstructionMethod;
  status: Status;
  version: string;
  summary?: ReconstructionSummary;
}

export interface MarkerCall {
  marker_id: string;
  chromosome: number;
  position: number;
  ref_allele: string;
  alt_allele: string;
  state: CallState;
  alleles: string[];
  feasible_alt_dosages?: number[];
  probabilities?: number[];
}

export interface ReconstructionResult {
  target_id: string;
  cohort: string;
  method: string;
  assembly: string;
  input_sha256: string;
  observedCount?: number;
  summary: ReconstructionSummary;
  calls: MarkerCall[];
}

const endpoint = '/api/v1/reconstructions';

export function jobIsActive(job: ReconstructionJob) {
  return job.status === 'queued' || job.status === 'running';
}

function invalidPayload(): never {
  throw new Error('The reconstruction service returned an unexpected response.');
}

function object(value: unknown): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) invalidPayload();
  return value as Record<string, unknown>;
}

function text(value: unknown): string {
  if (typeof value !== 'string' || value.trim().length === 0) invalidPayload();
  return value;
}

function integer(value: unknown, min = 0): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < min) invalidPayload();
  return value;
}

function summary(value: unknown): ReconstructionSummary {
  const counts = object(value);
  const parsed = {
    total: integer(counts.total),
    two_copy: integer(counts.two_copy),
    one_copy: integer(counts.one_copy),
    unresolved: integer(counts.unresolved),
    conflict: integer(counts.conflict),
  };
  if (callStates.reduce((sum, state) => sum + parsed[state], 0) !== parsed.total) invalidPayload();
  return parsed;
}

function parseJob(value: unknown, family: FamilyId, expectedId?: string, expectedMethod?: ReconstructionMethod): ReconstructionJob {
  const job = object(value);
  const id = text(job.id);
  const status = statuses.find((state) => state === job.status);
  const method = job.method;
  if (job.family !== family || !status || (expectedId && id !== expectedId) || (expectedMethod && method !== expectedMethod)
    || (method !== 'mendelian' && (family !== 'olt' || method !== 'alphapeel-linked'))) invalidPayload();

  return {
    id,
    family,
    method,
    status,
    version: text(job.version),
    summary: job.summary == null ? undefined : summary(job.summary),
  };
}

function parseCall(value: unknown, method: ReconstructionMethod): MarkerCall {
  const marker = object(value);
  const state = callStates.find((option) => option === marker.state);
  if (!state || !Array.isArray(marker.alleles)) invalidPayload();

  const ref_allele = text(marker.ref_allele);
  const alt_allele = text(marker.alt_allele);
  const alleles = marker.alleles.map(text);
  const supportedCopies = state === 'two_copy' ? 2 : state === 'one_copy' ? 1 : 0;
  if (alleles.length !== supportedCopies || alleles.some((allele) => allele !== ref_allele && allele !== alt_allele)) invalidPayload();

  let evidence: Pick<MarkerCall, 'feasible_alt_dosages' | 'probabilities'>;
  if (method === 'mendelian') {
    if (!Array.isArray(marker.feasible_alt_dosages)) invalidPayload();
    const dosages = marker.feasible_alt_dosages.map((dosage) => integer(dosage));
    if (dosages.some((dosage) => dosage > 2) || (state === 'conflict') !== (dosages.length === 0)) invalidPayload();
    evidence = { feasible_alt_dosages: dosages };
  } else {
    const probabilities: unknown = marker.probabilities;
    if (!Array.isArray(probabilities) || probabilities.length !== 3 || state === 'conflict') invalidPayload();
    evidence = { probabilities: probabilities.map((probability: unknown) => {
      if (typeof probability !== 'number' || !Number.isFinite(probability) || probability < 0 || probability > 1) invalidPayload();
      return probability;
    }) };
  }

  return {
    marker_id: text(marker.marker_id),
    chromosome: integer(marker.chromosome, 1),
    position: integer(marker.position, 1),
    ref_allele,
    alt_allele,
    state,
    alleles,
    ...evidence,
  };
}

function parseResult(value: unknown, job: ReconstructionJob, targetId: string): ReconstructionResult {
  const result = object(value);
  const method = job.method === 'mendelian' ? 'mendelian-v1' : job.method;
  if (result.family !== job.family || result.target_id !== targetId || result.method !== method || !Array.isArray(result.calls)) invalidPayload();

  const counts = summary(result.summary);
  const calls = result.calls.map((call) => parseCall(call, job.method));
  const byState = { two_copy: 0, one_copy: 0, unresolved: 0, conflict: 0 };
  for (const marker of calls) byState[marker.state] += 1;
  if (calls.length !== counts.total || callStates.some((state) => byState[state] !== counts[state]
    || (job.summary !== undefined && counts[state] !== job.summary[state]))) invalidPayload();

  const provenance = result.provenance == null ? undefined : object(result.provenance);
  const observed = provenance?.[job.method === 'mendelian' ? 'observed_count' : 'observer_count'];

  return {
    target_id: targetId,
    cohort: text(result.cohort),
    method,
    assembly: text(result.assembly),
    input_sha256: text(result.input_sha256),
    observedCount: observed == null ? undefined : integer(observed),
    summary: counts,
    calls,
  };
}

export class RequestError extends Error {
  constructor(readonly status: number, message: string, readonly code?: string) {
    super(message);
  }
}

async function request(url: string, options: RequestInit): Promise<unknown> {
  const timeout = AbortSignal.timeout(10_000);
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout;
  const response = await fetch(url, { ...options, signal, cache: 'no-store' });
  if (!response.ok) {
    const error: unknown = await response.json().catch(() => undefined);
    const message = error && typeof error === 'object' && 'message' in error ? error.message : undefined;
    const code = error && typeof error === 'object' && 'code' in error ? error.code : undefined;
    const detail = typeof message === 'string' && message.trim()
      ? message
      : `The reconstruction service returned HTTP ${response.status}.`;
    throw new RequestError(response.status, detail, typeof code === 'string' ? code : undefined);
  }
  return response.json();
}

function jobUrl(id: string) {
  return `${endpoint}/${encodeURIComponent(id)}`;
}

export function resultUrl(id: string) {
  return `${jobUrl(id)}/result`;
}

export async function createReconstruction(family: FamilyId, method: ReconstructionMethod) {
  return parseJob(await request(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ family, method }),
  }), family, undefined, method);
}

export async function readReconstruction(family: FamilyId, id: string, signal: AbortSignal) {
  return parseJob(await request(jobUrl(id), { signal }), family, id);
}

export async function cancelReconstruction(family: FamilyId, id: string) {
  return parseJob(await request(jobUrl(id), { method: 'DELETE' }), family, id);
}

export async function readReconstructionResult(job: ReconstructionJob, targetId: string, signal: AbortSignal) {
  return parseResult(await request(resultUrl(job.id), { signal }), job, targetId);
}

export async function hasLinkedMethod(signal: AbortSignal) {
  const data = object(await request(`${endpoint}/methods?family=olt`, { signal }));
  return Array.isArray(data.methods) && data.methods.includes('alphapeel-linked');
}
