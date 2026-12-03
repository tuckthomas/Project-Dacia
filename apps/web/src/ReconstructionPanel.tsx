import { useEffect, useState } from 'react';
import { Surface } from './ui';
import {
  callStates, cancelReconstruction, createReconstruction, hasLinkedMethod, jobIsActive,
  readReconstruction, readReconstructionResult, RequestError, resultUrl,
} from './reconstruction';
import type {
  CallState, FamilyId, ReconstructionJob, ReconstructionMethod, ReconstructionResult, ReconstructionSummary,
} from './reconstruction';
import './reconstruction.css';

const methodLabels = {
  mendelian: 'Native direct inheritance',
  'alphapeel-linked': 'AlphaPeel linked markers',
};
const stateLabels = { two_copy: 'Two copies', one_copy: 'One copy', unresolved: 'Unresolved', conflict: 'Conflict' };
const statusLabels = { queued: 'Queued', running: 'Running', succeeded: 'Completed', failed: 'Failed', cancelled: 'Cancelled' };
const count = new Intl.NumberFormat('en');
const probability = new Intl.NumberFormat('en', { maximumFractionDigits: 6 });
const pageSize = 25;

function storageKey(family: FamilyId) {
  return `dacia-reconstruction-v1:${family}`;
}

function storedJobId(family: FamilyId) {
  try {
    return window.localStorage.getItem(storageKey(family)) || undefined;
  } catch {
    return undefined;
  }
}

function saveJobId(family: FamilyId, id: string) {
  try {
    window.localStorage.setItem(storageKey(family), id);
  } catch {
    // In browsers with storage disabled, tracking still works for this page visit.
  }
}

function forgetJobId(family: FamilyId, id: string) {
  try {
    if (storedJobId(family) === id) window.localStorage.removeItem(storageKey(family));
  } catch {
    // Failure to access browser storage does not affect the server job.
  }
}

function errorMessage(error: unknown, fallback: string) {
  return error instanceof RequestError ? `${fallback} ${error.message}` : fallback;
}

function MethodDescription({ method }: { method: ReconstructionMethod }) {
  return method === 'mendelian'
    ? <p>Checks each DNA site separately. Supported copies are shared by every possible genotype under the family’s inheritance rules. A conflict means no genotype fits.</p>
    : <p>Runs AlphaPeel across nearby markers with the 86-relative Olt cohort. A pair is shown at model probability of at least 90%. If a pair falls below the cutoff, one letter can be shown when its presence reaches 90%.</p>;
}

function ResultSummary({ summary, linked }: { summary: ReconstructionSummary; linked: boolean }) {
  return <div className="run-summary">
    <h3>Reconstruction summary</h3>
    <p>{count.format(summary.total)} markers evaluated. {linked ? 'Copy counts describe model predictions under the probability rules.' : 'Copy counts describe which letters the family data support.'}</p>
    <dl className="run-counts">
      {callStates.filter((state) => !linked || state !== 'conflict').map((state) => <Surface as="div" variant="inset" className={`run-count run-${state}`} key={state}>
        <dt>{stateLabels[state]}</dt><dd>{count.format(summary[state])}</dd>
      </Surface>)}
    </dl>
  </div>;
}

function MarkerResults({ result, linked }: { result: ReconstructionResult; linked: boolean }) {
  const [query, setQuery] = useState('');
  const [state, setState] = useState<'all' | CallState>('all');
  const [page, setPage] = useState(0);
  const needle = query.trim().toLowerCase().replaceAll(',', '');
  const matches = result.calls.filter((marker) => (state === 'all' || marker.state === state) && (
    marker.marker_id.toLowerCase().includes(needle) || `chr${marker.chromosome}:${marker.position}`.includes(needle)
  ));
  const first = page * pageSize;
  const current = matches.slice(first, first + pageSize);
  const pages = Math.max(1, Math.ceil(matches.length / pageSize));

  return <>
    <h3>Marker results</h3>
    <p className="run-marker-description">{result.assembly}, 1-based positions. DNA letters are unordered. {linked
      ? 'Model probabilities are shown in the order REF/REF, REF/ALT, ALT/ALT.'
      : 'Feasible ALT counts show how many alternate letters are possible under the inheritance rules.'}</p>
    <div className="marker-filters">
      <label>Search markers <input type="search" value={query} placeholder="rsID or chr:position" onChange={(event) => {
        setQuery(event.currentTarget.value);
        setPage(0);
      }} /></label>
      <label>Filter by state <select value={state} onChange={(event) => {
        const selected = callStates.find((option) => option === event.currentTarget.value);
        setState(selected ?? 'all');
        setPage(0);
      }}>
        <option value="all">All states</option>
        {callStates.filter((option) => !linked || option !== 'conflict').map((option) => <option key={option} value={option}>{stateLabels[option]}</option>)}
      </select></label>
    </div>
    <p className="marker-rows" role="status">{matches.length === 0
      ? 'No markers match this filter.'
      : `Showing ${count.format(first + 1)}–${count.format(first + current.length)} of ${count.format(matches.length)} markers.`}</p>
    {current.length > 0 && <div className="report-table-scroll marker-table" role="region" aria-label="Scrollable marker results" tabIndex={0}>
      <table className="report-table">
        <caption className="sr-only">Marker results</caption>
        <thead><tr>
          <th scope="col">Marker</th><th scope="col">Position</th><th scope="col">REF / ALT</th><th scope="col">State</th>
          <th scope="col">{linked ? 'Predicted letters' : 'Supported letters'}</th>
          <th scope="col">{linked ? 'Genotype probabilities' : 'Feasible ALT counts'}</th>
        </tr></thead>
        <tbody>{current.map((marker) => <tr key={`${marker.chromosome}:${marker.position}:${marker.marker_id}`}>
          <th scope="row">{marker.marker_id}</th>
          <td>{marker.chromosome}:{count.format(marker.position)}</td>
          <td>{marker.ref_allele} / {marker.alt_allele}</td>
          <td>{stateLabels[marker.state]}</td>
          <td>{marker.alleles.join(' / ') || 'None'}</td>
          <td>{linked ? marker.probabilities?.map((value) => probability.format(value)).join(' / ')
            : marker.feasible_alt_dosages?.join(', ') || 'None'}</td>
        </tr>)}</tbody>
      </table>
    </div>}
    {pages > 1 && <nav className="marker-pages" aria-label="Marker results pages">
      <button type="button" className="run-secondary" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous page</button>
      <span>Page {count.format(page + 1)} of {count.format(pages)}</span>
      <button type="button" className="run-secondary" disabled={page + 1 >= pages} onClick={() => setPage(page + 1)}>Next page</button>
    </nav>}
  </>;
}

function CompletedRun({ job, targetId }: { job: ReconstructionJob; targetId: string }) {
  const [show, setShow] = useState(job.summary === undefined);
  const [result, setResult] = useState<ReconstructionResult>();
  const [error, setError] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const linked = job.method === 'alphapeel-linked';
  const summary = result?.summary ?? job.summary;

  useEffect(() => {
    if (!show || result) return;
    const controller = new AbortController();
    readReconstructionResult(job, targetId, controller.signal)
      .then((loaded) => { if (!controller.signal.aborted) setResult(loaded); })
      .catch((failure: unknown) => {
        if (!controller.signal.aborted) setError(errorMessage(failure, 'Could not load the marker results.'));
      });
    return () => controller.abort();
  }, [job, targetId, show, result, attempt]);

  return <div className="completed-run">
    {summary && <ResultSummary summary={summary} linked={linked} />}
    <div className="run-controls">
      <button type="button" className="run-secondary" aria-expanded={show} aria-controls="live-marker-results" onClick={() => {
        setError(undefined);
        setShow((visible) => !visible);
      }}>{show ? 'Hide marker results' : 'View marker results'}</button>
      <a className="run-download" href={resultUrl(job.id)} download={`dacia-${job.family}-${job.id}.json`}>Download result JSON</a>
    </div>
    <div id="live-marker-results" className="live-marker-results" hidden={!show}>
      {show && !result && !error && <p role="status">Loading marker results…</p>}
      {show && error && <div className="run-error">
        <p role="alert">{error}</p>
        <button type="button" className="run-secondary" onClick={() => {
          setError(undefined);
          setAttempt((value) => value + 1);
        }}>Retry marker results</button>
      </div>}
      {result && <>
        <MarkerResults result={result} linked={linked} />
        <details className="run-details">
          <summary>Run details</summary>
          <dl><div><dt>Run ID</dt><dd>{job.id}</dd></div><div><dt>Method version</dt><dd>{job.version}</dd></div>
            <div><dt>Cohort</dt><dd>{result.cohort}</dd></div>
            {result.observedCount !== undefined && <div><dt>Relatives tested</dt><dd>{count.format(result.observedCount)}</dd></div>}
            <div><dt>Input SHA-256</dt><dd>{result.input_sha256}</dd></div>
          </dl>
        </details>
      </>}
    </div>
  </div>;
}

type Tracking = { id: string; job?: ReconstructionJob };

export function Reconstruction({ family, targetId }: { family: FamilyId; targetId: string }) {
  const [tracking, setTracking] = useState<Tracking | undefined>(() => {
    const id = storedJobId(family);
    return id ? { id } : undefined;
  });
  const [action, setAction] = useState<'start' | 'cancel'>();
  const [actionError, setActionError] = useState<string>();
  const [pollError, setPollError] = useState<string>();
  const [linkedAvailable, setLinkedAvailable] = useState(false);
  const [capabilityAttempt, setCapabilityAttempt] = useState(0);
  const [method, setMethod] = useState<ReconstructionMethod>('mendelian');
  const id = tracking?.id;
  const job = tracking?.job;
  const active = job ? jobIsActive(job) : Boolean(id);
  const watch = active && action !== 'cancel' && !pollError;
  const selectedMethod = active && job ? job.method : method;

  useEffect(() => {
    if (family !== 'olt') return;
    const controller = new AbortController();
    let checking = false;

    async function refreshMethods() {
      if (document.visibilityState === 'hidden' || checking) return;
      checking = true;
      const available = await hasLinkedMethod(controller.signal).catch(() => false);
      checking = false;
      if (controller.signal.aborted) return;
      setLinkedAvailable(available);
      if (!available) setMethod('mendelian');
    }

    void refreshMethods();
    const interval = window.setInterval(refreshMethods, 15_000);
    window.addEventListener('focus', refreshMethods);
    document.addEventListener('visibilitychange', refreshMethods);
    return () => {
      controller.abort();
      window.clearInterval(interval);
      window.removeEventListener('focus', refreshMethods);
      document.removeEventListener('visibilitychange', refreshMethods);
    };
  }, [family, capabilityAttempt]);

  useEffect(() => {
    if (!id || !watch) return;
    const controller = new AbortController();
    let timer: number | undefined;

    async function refresh(jobId: string) {
      try {
        const updated = await readReconstruction(family, jobId, controller.signal);
        if (controller.signal.aborted) return;
        setTracking((current) => current?.id === jobId && (!current.job || jobIsActive(current.job))
          ? { id: jobId, job: updated } : current);
        if (jobIsActive(updated)) timer = window.setTimeout(() => { void refresh(jobId); }, 800);
      } catch (error) {
        if (controller.signal.aborted) return;
        if (error instanceof RequestError && error.status === 404) {
          forgetJobId(family, jobId);
          setTracking(undefined);
          setActionError('The saved reconstruction is unavailable. You can calculate a new run.');
        } else {
          setPollError(errorMessage(error, 'Could not check the reconstruction status.'));
        }
      }
    }

    void refresh(id);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [family, id, watch]);

  async function start() {
    if (action || active) return;
    setAction('start');
    setActionError(undefined);
    try {
      const created = await createReconstruction(family, method);
      saveJobId(family, created.id);
      setTracking({ id: created.id, job: created });
    } catch (error) {
      setActionError(errorMessage(error, 'Could not start the reconstruction.'));
      if (method === 'alphapeel-linked' && error instanceof RequestError && error.code === 'method_unavailable') {
        setMethod('mendelian');
        setLinkedAvailable(false);
        setCapabilityAttempt((value) => value + 1);
      }
    } finally {
      setAction(undefined);
    }
  }

  async function cancel() {
    if (!job || !jobIsActive(job) || action) return;
    setAction('cancel');
    setActionError(undefined);
    try {
      const updated = await cancelReconstruction(family, job.id);
      setTracking({ id: updated.id, job: updated });
    } catch (error) {
      setActionError(errorMessage(error, 'Could not cancel the reconstruction.'));
    } finally {
      setPollError(undefined);
      setAction(undefined);
    }
  }

  return <Surface className="research-section live-reconstruction" id="live-reconstruction" aria-labelledby="live-reconstruction-title" tabIndex={-1}>
    <div className="research-section-heading">
      <h2 id="live-reconstruction-title">Live reconstruction</h2>
      <p>Calculate a new result with this family’s original simulated DNA. The results below come from your run. The published studies use their frozen results.</p>
    </div>
    {linkedAvailable ? <label className="run-method">Reconstruction method
      <select value={selectedMethod} disabled={active || Boolean(action)} onChange={(event) => {
        setMethod(event.currentTarget.value === 'alphapeel-linked' ? 'alphapeel-linked' : 'mendelian');
      }}><option value="mendelian">{methodLabels.mendelian}</option>
        <option value="alphapeel-linked">{methodLabels['alphapeel-linked']}</option></select>
    </label> : <p className="run-method-name">{methodLabels[selectedMethod]}</p>}
    <div className="run-method-description"><MethodDescription method={selectedMethod} /></div>
    <div className="run-controls">
      <button type="button" className="action-button" disabled={active || Boolean(action)} onClick={start}>
        {action === 'start' ? 'Starting reconstruction…' : 'Calculate new reconstruction'}
      </button>
      {job && jobIsActive(job) && <button type="button" className="run-secondary" disabled={Boolean(action)} onClick={cancel}>
        {action === 'cancel' ? 'Cancelling reconstruction…' : 'Cancel reconstruction'}
      </button>}
    </div>
    {actionError && <p className="run-error" role="alert">{actionError}</p>}
    {pollError && <div className="run-error">
      <p role="alert">{pollError}</p>
      <button type="button" className="run-secondary" onClick={() => setPollError(undefined)}>Retry status</button>
    </div>}
    <div className="run-status" role="status" aria-atomic="true">
      {id && !job && !pollError && <p>Checking the saved reconstruction…</p>}
      {job && <p><strong>{statusLabels[job.status]}</strong>{' '}<span>{methodLabels[job.method]}</span>
        {job.status === 'failed' && <> <span>Calculate a new reconstruction to try again.</span></>}
      </p>}
    </div>
    {job?.status === 'succeeded' && <CompletedRun key={job.id} job={job} targetId={targetId} />}
  </Surface>;
}
