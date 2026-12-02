import type { ReportComparison, ResearchReport } from './report';

const formatCount = new Intl.NumberFormat('en');
const formatPercent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 });
const formatDecimal = new Intl.NumberFormat('en', { maximumFractionDigits: 1 });

function rate(numerator: number, denominator: number) {
  if (denominator === 0) return 'Undefined';
  const fraction = numerator / denominator;
  if (fraction > 0 && fraction < 0.0005) return '<0.1%';
  if (fraction > 0.9995 && fraction < 1) return '>99.9%';
  return formatPercent.format(fraction);
}

function evidenceCategories(evidence: ResearchReport['evidence']) {
  return [
    { key: 'both', label: 'Both copies', count: evidence.both },
    { key: 'one', label: 'One copy', count: evidence.one },
    { key: 'neither', label: 'Neither copy', count: evidence.neither },
  ];
}

export function EvidenceGraphic({ evidence, guide }: { evidence: ResearchReport['evidence']; guide: boolean }) {
  const categories = evidenceCategories(evidence);
  return <figure className="evidence-figure" aria-labelledby="direct-evidence-title">
    <figcaption>
      <strong id="direct-evidence-title">{guide ? 'What the family evidence establishes' : 'Direct evidence by allele copy'}</strong>
      <span>{formatCount.format(evidence.scorable)} {guide ? 'DNA sites checked' : 'scorable loci'}</span>
    </figcaption>
    <div className="evidence-bar" aria-hidden="true">
      {categories.map(({ key, count }) => count > 0 && <span
        key={key}
        className={`evidence-band evidence-${key}`}
        style={{ flexGrow: count }}
      />)}
    </div>
    <ul className="evidence-legend" role="list">
      {categories.map(({ key, label, count }) => <li key={key}>
        <span className={`evidence-swatch evidence-${key}`} aria-hidden="true" />
        <strong>{label}</strong>
        <span className="evidence-count">{formatCount.format(count)} {guide ? 'sites' : 'loci'} <span>· {rate(count, evidence.scorable)}</span></span>
      </li>)}
    </ul>
  </figure>;
}

export function GuideModelSummary({ report }: { report: ResearchReport }) {
  const { model, evidence } = report;
  const correct = formatCount.format(model.correct);
  const accepted = formatCount.format(model.accepted);
  const threshold = formatPercent.format(model.threshold);

  return <section className="guide-model-summary" aria-labelledby="guide-model-title">
    <h3 id="guide-model-title">What the software got right</h3>
    <p className="guide-model-cohort"><strong>Relatives in the original run</strong> {report.cohort}</p>
    <p className="guide-yield">
      <strong>{correct} <span>of</span> {formatCount.format(evidence.scorable)}</strong>
      <span>{rate(model.correct, evidence.scorable)} of all DNA sites checked had both letters correct</span>
    </p>
    {model.accepted > 0
      ? <p>Where the software gave both letters with a confidence score of at least {threshold}, {correct} of {accepted} matched the hidden answers ({rate(model.correct, model.accepted)}).</p>
      : <p>The software accepted no two-letter answers at its {threshold} confidence cutoff.</p>}
  </section>;
}

interface Metric {
  key: string;
  label: string;
  count: number;
  denominator: number;
}

function MetricRows({ metrics }: { metrics: Metric[] }) {
  return <>{metrics.map((metric) => <tr key={metric.key}>
    <th scope="row">{metric.label}</th>
    <td>{formatCount.format(metric.count)}</td>
    <td>{formatCount.format(metric.denominator)}</td>
    <td>{rate(metric.count, metric.denominator)}</td>
  </tr>)}</>;
}

export function ReportMetrics({ report, intro }: { report: ResearchReport; intro: string }) {
  const { evidence, model } = report;
  const directMetrics = evidenceCategories(evidence).map(({ key, label, count }) => ({
    key, label, count, denominator: evidence.scorable,
  }));
  const modelMetrics = [
    { key: 'accepted', label: 'Accepted full calls (call coverage)', count: model.accepted, denominator: evidence.scorable },
    { key: 'correct', label: 'Correct full calls among accepted calls', count: model.correct, denominator: model.accepted },
    { key: 'total-correct', label: 'Correct full calls across all scorable loci', count: model.correct, denominator: evidence.scorable },
  ];

  return <section className="research-section report-findings" id="metrics" aria-labelledby="metrics-title">
    <div className="research-section-heading">
      <h2 id="metrics-title">Study results</h2>
      <p>{intro}</p>
    </div>
    <div className="report-context">
      <div><h3>Scope</h3><p>{report.scope}</p></div>
      <div><h3>Study cohort</h3><p>{report.cohort}</p></div>
    </div>
    <EvidenceGraphic evidence={evidence} guide={false} />
    <div className="report-table-scroll" role="region" aria-label="Metric comparison table" tabIndex={0}>
      <table className="report-table metric-table">
        <caption>Metric comparison</caption>
        <thead><tr>
          <th scope="col">Metric</th><th scope="col">Loci</th><th scope="col">Denominator (loci)</th><th scope="col">Share</th>
        </tr></thead>
        <tbody>
          <tr className="table-group"><th scope="rowgroup" colSpan={4}>Direct evidence</th></tr>
          <MetricRows metrics={directMetrics} />
        </tbody>
        <tbody>
          <tr className="table-group"><th scope="rowgroup" colSpan={4}>{model.engine} · {formatPercent.format(model.threshold)} acceptance threshold</th></tr>
          <MetricRows metrics={modelMetrics} />
        </tbody>
      </table>
    </div>
  </section>;
}

function perHundred(comparison: ReportComparison) {
  return comparison.scorable === 0 ? undefined : comparison.correct / comparison.scorable * 100;
}

function perHundredLabel(comparison: ReportComparison) {
  const value = perHundred(comparison);
  if (value === undefined) return 'Undefined';
  if (value > 0 && value < 0.05) return '<0.1';
  return formatDecimal.format(value);
}

function ComparisonTable({ comparisons }: { comparisons: ReportComparison[] }) {
  return <div className="report-table-scroll" role="region" aria-label="Scenario comparison table" tabIndex={0}>
    <table className="report-table metric-table">
      <caption>Scenario comparison</caption>
      <thead><tr>
        <th scope="col">Relatives included</th><th scope="col">Sites checked</th><th scope="col">Accepted full calls</th>
        <th scope="col">Correct full calls</th><th scope="col">Correct per 100 sites</th>
      </tr></thead>
      <tbody>{comparisons.map((comparison) => <tr key={comparison.label}>
        <th scope="row">{comparison.label}</th>
        <td>{formatCount.format(comparison.scorable)}</td>
        <td>{formatCount.format(comparison.accepted)}</td>
        <td>{formatCount.format(comparison.correct)}</td>
        <td>{perHundredLabel(comparison)}</td>
      </tr>)}</tbody>
    </table>
  </div>;
}

export function ScenarioComparison({ comparisons, guide, note }: { comparisons: ReportComparison[]; guide: boolean; note?: string }) {
  if (comparisons.length === 0) return null;

  const largest = Math.max(...comparisons.map((entry) => perHundred(entry) ?? 0));
  const max = Math.max(10, Math.ceil(largest / 10) * 10);
  const comparisonTable = <ComparisonTable comparisons={comparisons} />;

  return <section className="research-section report-scenarios" id="report-scenarios" aria-labelledby="scenario-title">
    <div className="research-section-heading">
      <h2 id="scenario-title">{guide ? 'What changes with different relatives?' : 'Results by family scenario'}</h2>
      <p>{guide
        ? 'The bars count correct two-letter answers the model gave for every 100 DNA sites checked in each scenario.'
        : 'Correct accepted full calls per 100 scorable site observations within each scenario. The comparison counts use their own denominators.'}</p>
    </div>
    <figure className="scenario-figure" aria-label="Correct full calls per 100 sites by scenario">
      <div className="scenario-scale" aria-hidden="true">
        <div className="scenario-axis"><span>0</span><span>{max / 2}</span><span>{max}</span></div>
      </div>
      <ul className="scenario-bars" role="list">
        {comparisons.map((entry) => <li key={entry.label}>
          <span className="scenario-label">{entry.label}</span>
          <span className="scenario-track" aria-hidden="true"><span style={{ width: `${(perHundred(entry) ?? 0) / max * 100}%` }} /></span>
          <strong className="scenario-value">{perHundredLabel(entry)}<span className="sr-only"> correct per 100 sites</span></strong>
        </li>)}
      </ul>
      {note && <figcaption className="scenario-note">{note}</figcaption>}
    </figure>
    {guide ? <details className="scenario-details"><summary>Show exact comparison counts</summary>{comparisonTable}</details> : comparisonTable}
  </section>;
}
