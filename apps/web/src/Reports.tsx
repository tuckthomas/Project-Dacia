import { useEffect, useState } from 'react';
import { Workspace } from './Workspace';
import { loadReport, reportExamples } from './report';
import type { ReportExample, ResearchReport } from './report';

const formatCount = new Intl.NumberFormat('en');
const formatPercent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 });

function rate(numerator: number, denominator: number) {
  if (denominator === 0) return 'Undefined';
  const fraction = numerator / denominator;
  if (fraction > 0 && fraction < 0.0005) return '<0.1%';
  if (fraction > 0.9995 && fraction < 1) return '>99.9%';
  return formatPercent.format(fraction);
}

export function ReportIndex() {
  useEffect(() => {
    document.title = 'Research reports | Project Dacia';
  }, []);

  return <div className="report-index">
    <header className="report-index-heading">
      <h1>Research reports</h1>
      <p>Explore two historical family pedigrees and the results of simulated inheritance studies.</p>
    </header>
    <div className="report-cards">
      {reportExamples.map((example) => <a className="report-card" key={example.id} href={`/reports/${example.id}`}>
        <div>
          <p className="report-card-region">{example.name}</p>
          <h2>{example.target}</h2>
          <p className="report-card-description">{example.family}</p>
        </div>
        <span className="report-card-arrow">Read report <span aria-hidden="true">→</span></span>
      </a>)}
    </div>
  </div>;
}

function ReportCover({ report }: { report: ResearchReport }) {
  return <>
    <a className="report-back" href="/reports"><span aria-hidden="true">←</span> All reports</a>
    <header className="report-cover">
      <div className="report-cover-copy">
        <p className="report-category">Synthetic inheritance study</p>
        <h1>{report.title}</h1>
        <p className="report-subtitle">{report.subtitle}</p>
        <a className="report-download" href={`/reports/${report.id}.pdf`} download>Download PDF <span aria-hidden="true">↓</span></a>
      </div>
      <dl className="report-cover-meta">
        <div><dt>Region</dt><dd>{report.region}</dd></div>
        <div><dt>Period</dt><dd>{report.period}</dd></div>
        <div><dt>Report</dt><dd>{report.report_id} · {report.revision}</dd></div>
      </dl>
    </header>
    <nav className="report-toc" aria-label="In this report">
      <a href="#metrics">Metrics</a>
      <a href="#family-pedigree">Pedigree</a>
      {report.sections.length > 0 && <a href="#report-notes">Methods and interpretation</a>}
      {report.sources.length > 0 && <a href="#report-sources">Sources</a>}
    </nav>
  </>;
}

function ReportFindings({ report }: { report: ResearchReport }) {
  const { evidence, model } = report;
  const categories = [
    { key: 'both', label: 'Both copies', count: evidence.both },
    { key: 'one', label: 'One copy', count: evidence.one },
    { key: 'neither', label: 'Neither copy', count: evidence.neither },
  ];
  const directMetrics = categories.map(({ key, label, count }) => ({
    key, label, count, denominator: evidence.scorable,
  }));
  const modelMetrics = [
    { key: 'accepted', label: 'Accepted full calls (call coverage)', count: model.accepted, denominator: evidence.scorable },
    { key: 'correct', label: 'Correct full calls among accepted calls', count: model.correct, denominator: model.accepted },
    { key: 'total-correct', label: 'Correct full calls across all scorable loci', count: model.correct, denominator: evidence.scorable },
  ];

  function metricRows(metrics: typeof directMetrics) {
    return metrics.map((metric) => <tr key={metric.key}>
      <th scope="row">{metric.label}</th>
      <td>{formatCount.format(metric.count)}</td>
      <td>{formatCount.format(metric.denominator)}</td>
      <td>{rate(metric.count, metric.denominator)}</td>
    </tr>);
  }

  return <section className="research-section report-findings" id="metrics" aria-labelledby="metrics-title">
    <div className="research-section-heading">
      <h2 id="metrics-title">Study results</h2>
      <p>{report.summary}</p>
    </div>
    <div className="report-context">
      <div><h3>Scope</h3><p>{report.scope}</p></div>
      <div><h3>Study cohort</h3><p>{report.cohort}</p></div>
    </div>
    <figure className="evidence-figure" aria-labelledby="direct-evidence-title">
      <figcaption id="direct-evidence-title">
        <strong>Direct evidence by allele copy</strong>
        <span>{formatCount.format(evidence.scorable)} scorable loci</span>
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
          <span className="evidence-count">{formatCount.format(count)} loci <span>· {rate(count, evidence.scorable)}</span></span>
        </li>)}
      </ul>
    </figure>
    <div className="report-table-scroll" role="region" aria-label="Metric comparison table" tabIndex={0}>
      <table className="report-table metric-table">
        <caption>Metric comparison</caption>
        <thead><tr>
          <th scope="col">Metric</th><th scope="col">Loci</th><th scope="col">Denominator (loci)</th><th scope="col">Share</th>
        </tr></thead>
        <tbody>
          <tr className="table-group"><th scope="rowgroup" colSpan={4}>Direct evidence</th></tr>
          {metricRows(directMetrics)}
        </tbody>
        <tbody>
          <tr className="table-group"><th scope="rowgroup" colSpan={4}>{model.engine} · {formatPercent.format(model.threshold)} acceptance threshold</th></tr>
          {metricRows(modelMetrics)}
        </tbody>
      </table>
    </div>
  </section>;
}

function ReportNotes({ report }: { report: ResearchReport }) {
  if (report.sections.length === 0) return null;

  return <section className="research-section report-notes" id="report-notes" aria-labelledby="report-notes-title">
    <div className="research-section-heading"><h2 id="report-notes-title">Methods and interpretation</h2></div>
    {report.sections.map(({ id, title, paragraphs, table }) => <section className="report-note" key={id}
      id={`report-section-${id}`} aria-labelledby={`report-heading-${id}`}>
      <h3 id={`report-heading-${id}`}>{title}</h3>
      {paragraphs.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
      {table && <div className="report-table-scroll" role="region" aria-label={`${title} table`} tabIndex={0}>
        <table className="report-table">
          <caption className="sr-only">{title}</caption>
          <thead><tr>{table.columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
          <tbody>{table.rows.map(([label, ...cells]) => <tr key={JSON.stringify([label, ...cells])}>
            <th scope="row">{label}</th>
            {cells.map((cell, index) => <td key={table.columns[index + 1]}>{cell}</td>)}
          </tr>)}</tbody>
        </table>
      </div>}
    </section>)}
  </section>;
}

function ReportContent({ report }: { report: ResearchReport }) {
  useEffect(() => {
    document.title = `${report.title} | Project Dacia`;
    const anchor = window.location.hash.slice(1);
    if (anchor && window.scrollY === 0) document.getElementById(anchor)?.scrollIntoView();
  }, [report.title]);

  const other = reportExamples.find(({ id }) => id !== report.id);
  return <article className="research-report">
    <ReportCover report={report} />
    <ReportFindings report={report} />
    <section className="research-section report-family" id="family-pedigree" aria-labelledby="family-title">
      <div className="research-section-heading">
        <h2 id="family-title">Family pedigree</h2>
        <p>Explore the parent–child links used in this study. Search for a person or switch to the relationship table.</p>
      </div>
      <Workspace pedigree={report.pedigree} initialPersonId={report.target_id} />
    </section>
    <ReportNotes report={report} />
    {report.sources.length > 0 && <section className="research-section report-sources" id="report-sources" aria-labelledby="report-sources-title">
      <div className="research-section-heading"><h2 id="report-sources-title">Sources</h2></div>
      <ul role="list">{report.sources.map(({ label, url }) => <li key={`${label}:${url}`}><a href={url}>{label}</a></li>)}</ul>
    </section>}
    {other && <footer className="report-footer">
      <a href="/reports">All reports</a>
      <a href={`/reports/${other.id}`}>Read the {other.name} report <span aria-hidden="true">→</span></a>
    </footer>}
  </article>;
}

type ReportState = { status: 'loading' | 'error' } | { status: 'ready'; report: ResearchReport };

export function ReportPage({ example }: { example: ReportExample }) {
  const [state, setState] = useState<ReportState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    document.title = `${example.name} research report | Project Dacia`;
    loadReport(example.id, controller.signal)
      .then((report) => { if (!controller.signal.aborted) setState({ status: 'ready', report }); })
      .catch(() => { if (!controller.signal.aborted) setState({ status: 'error' }); });
    return () => controller.abort();
  }, [example, attempt]);

  if (state.status === 'ready') return <ReportContent report={state.report} />;

  return <div className="report-index">
    <a className="report-back" href="/reports"><span aria-hidden="true">←</span> All reports</a>
    <header className="report-index-heading"><h1>{example.name} research report</h1></header>
    {state.status === 'loading' ? <section className="pane state-panel" role="status">
      <span className="loading-mark" aria-hidden="true" /><h2>Loading the report</h2>
    </section> : <section className="pane state-panel">
      <div role="alert"><h2>Couldn’t load the report</h2><p>The report data is unavailable.</p></div>
      <button type="button" className="action-button" onClick={() => {
        setState({ status: 'loading' });
        setAttempt((value) => value + 1);
      }}>Try again</button>
    </section>}
  </div>;
}
