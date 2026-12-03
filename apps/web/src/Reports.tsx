import { useEffect, useState } from 'react';
import type { KeyboardEvent } from 'react';
import { Reconstruction } from './ReconstructionPanel';
import { EvidenceGraphic, GuideModelSummary, ReportMetrics, ScenarioComparison } from './ReportEvidence';
import { Workspace } from './Workspace';
import { Surface } from './ui';
import { loadReport, reportExamples } from './report';
import type { ReportEditionId, ReportExample, ReportSection, ReportTable, ResearchReport } from './report';

const reportEditions = [
  { id: 'guide', label: 'Family guide', downloadLabel: 'Download family guide PDF' },
  { id: 'technical', label: 'Technical report', downloadLabel: 'Download technical report PDF' },
] as const;

type EditionLink = typeof reportEditions[number];
const linkedSectionId = 'linked-family-comparison';
const externalSectionId = 'external-engine-comparison';

function currentEdition(): ReportEditionId {
  return new URLSearchParams(window.location.search).get('view') === 'technical' ? 'technical' : 'guide';
}

function reportHref(id: ReportExample['id'], edition: ReportEditionId) {
  return `/reports/${id}${edition === 'technical' ? '?view=technical' : ''}`;
}

export function ReportIndex() {
  useEffect(() => {
    document.title = 'Research reports | Project Dacia';
  }, []);

  return <div className="report-index">
    <header className="report-index-heading">
      <h1>Research reports</h1>
      <p>Explore historical and fictional family pedigrees through simulated inheritance studies. Each study has a family guide and a technical report.</p>
    </header>
    <div className="report-cards">
      {reportExamples.map((example) => <Surface as="article" className={`report-card report-example-${example.id}`} key={example.id}>
        <div>
          <p className="report-card-region">{example.name}</p>
          <h2>{example.target}</h2>
          <p className="report-card-description">{example.family}</p>
        </div>
        <div className="report-card-actions">
          <a className="report-card-arrow" href={reportHref(example.id, 'guide')} aria-label={`Read family guide for ${example.target}, ${example.name}`}>Read family guide</a>
          <a href={`/trees/${example.id}`} aria-label={`Explore family tree for ${example.target}, ${example.name}`}>Explore family tree</a>
        </div>
      </Surface>)}
    </div>
  </div>;
}

function ReportCover({ report, treeHref }: { report: ResearchReport; treeHref: string }) {
  return <>
    <a className="report-back" href="/reports"><span aria-hidden="true">←</span> All reports</a>
    <header className="report-cover">
      <div className="report-cover-copy">
        <p className="report-category">Simulated inheritance study</p>
        <h1>{report.title}</h1>
        <p className="report-subtitle">{report.subtitle}</p>
        <a className="report-run-link" href={treeHref}>Explore family tree →</a>
        <a className="report-run-link" href="#live-reconstruction">Run reconstruction <span aria-hidden="true">↓</span></a>
      </div>
      <dl className="report-cover-meta">
        <div><dt>Region</dt><dd>{report.region}</dd></div>
        <div><dt>Period</dt><dd>{report.period}</dd></div>
        <div><dt>Report</dt><dd>{report.report_id} · {report.revision}</dd></div>
      </dl>
    </header>
  </>;
}

function EditionTabs({ selected, onSelect }: { selected: ReportEditionId; onSelect: (edition: ReportEditionId) => void }) {
  function navigate(event: KeyboardEvent<HTMLButtonElement>) {
    const { key } = event;
    if (event.altKey || event.ctrlKey || event.metaKey) return;

    let next: ReportEditionId;
    if (key === 'Home') next = 'guide';
    else if (key === 'End') next = 'technical';
    else if (key === 'ArrowLeft' || key === 'ArrowRight') next = selected === 'guide' ? 'technical' : 'guide';
    else return;

    event.preventDefault();
    onSelect(next);
    document.getElementById(`edition-tab-${next}`)?.focus();
  }

  return <div className="edition-tabs" role="tablist" aria-label="Report edition">
    {reportEditions.map(({ id, label }) => <button
      key={id}
      id={`edition-tab-${id}`}
      type="button"
      role="tab"
      aria-selected={selected === id}
      aria-controls={`edition-panel-${id}`}
      tabIndex={selected === id ? 0 : -1}
      onClick={() => onSelect(id)}
      onKeyDown={navigate}
    >{label}</button>)}
  </div>;
}

function EditionActions({ report, edition, hasNotes, hasLinkedFollowUp, hasExternalComparison }: {
  report: ResearchReport;
  edition: EditionLink;
  hasNotes: boolean;
  hasLinkedFollowUp: boolean;
  hasExternalComparison: boolean;
}) {
  const guide = edition.id === 'guide';
  const file = report.editions ? `${report.id}-${edition.id}.pdf` : `${report.id}.pdf`;
  const downloadLabel = report.editions ? edition.downloadLabel : 'Download original report PDF';

  return <div className="edition-actions">
    <a className="report-download" href={`/reports/${file}`} download>
      {downloadLabel} <span aria-hidden="true">↓</span>
    </a>
    <nav className="report-toc" aria-label="In this report">
      {hasLinkedFollowUp && <a href={`#report-section-${linkedSectionId}`}>Linked-marker results</a>}
      {hasExternalComparison && <a href={`#report-section-${externalSectionId}`}>External engine results</a>}
      <a href="#metrics">{hasLinkedFollowUp ? 'Original results' : guide ? 'Family evidence' : 'Metrics'}</a>
      {report.comparisons.length > 0 && <a href="#report-scenarios">Scenarios</a>}
      {hasNotes && <a href="#report-notes">{guide ? 'What to know' : 'Methods and interpretation'}</a>}
      <a href="#family-pedigree">Pedigree</a>
      {report.sources.length > 0 && <a href="#report-sources">Sources</a>}
    </nav>
  </div>;
}

function GuideOverview({ report, intro }: { report: ResearchReport; intro: string }) {
  return <section className="research-section guide-overview" id="metrics" aria-labelledby="guide-heading">
    <div className="research-section-heading guide-intro">
      <h2 id="guide-heading">What the family tells us</h2>
      <p>{intro}</p>
      <aside className="guide-scope" aria-label="Study scope">{report.scope}</aside>
    </div>
    <GuideModelSummary report={report} />
    <EvidenceGraphic evidence={report.evidence} guide />
  </section>;
}

function SectionTable({ title, table }: { title: string; table: ReportTable }) {
  return <div className="report-table-scroll" role="region" aria-label={`${title} table`} tabIndex={0}>
    <table className="report-table">
      <caption className="sr-only">{title}</caption>
      <thead><tr>{table.columns.map((column) => <th key={column} scope="col">{column}</th>)}</tr></thead>
      <tbody>{table.rows.map(([label, ...cells]) => <tr key={JSON.stringify([label, ...cells])}>
        <th scope="row">{label}</th>
        {cells.map((cell, index) => <td key={table.columns[index + 1]}>{cell}</td>)}
      </tr>)}</tbody>
    </table>
  </div>;
}

function StudyComparison({ section }: { section: ReportSection }) {
  const { id, title, paragraphs, table } = section;
  return <section className="research-section research-comparison" id={`report-section-${id}`} aria-labelledby={`report-heading-${id}`}>
    <div className="research-section-heading">
      <h2 id={`report-heading-${id}`}>{title}</h2>
      {paragraphs.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
    </div>
    {table && <SectionTable title={title} table={table} />}
  </section>;
}

function ReportNotes({ sections, guide }: { sections: ReportSection[]; guide: boolean }) {
  if (sections.length === 0) return null;

  return <section className="research-section report-notes" id="report-notes" aria-labelledby="report-notes-title">
    <div className="research-section-heading"><h2 id="report-notes-title">{guide ? 'What to know' : 'Methods and interpretation'}</h2></div>
    {sections.map(({ id, title, paragraphs, table }) => <section className="report-note" key={id}
      id={`report-section-${id}`} aria-labelledby={`report-heading-${id}`}>
      <h3 id={`report-heading-${id}`}>{title}</h3>
      {paragraphs.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
      {table && (guide ? <details className="scenario-details">
        <summary>Show table</summary><SectionTable title={title} table={table} />
      </details> : <SectionTable title={title} table={table} />)}
    </section>)}
  </section>;
}

function ReportContent({ report }: { report: ResearchReport }) {
  const [selected, setSelected] = useState(currentEdition);
  const treeHref = `/trees/${report.id}${selected === 'technical' ? '?view=technical' : ''}`;

  useEffect(() => {
    function restoreEdition() { setSelected(currentEdition()); }
    window.addEventListener('popstate', restoreEdition);
    return () => window.removeEventListener('popstate', restoreEdition);
  }, []);

  useEffect(() => {
    const edition = reportEditions.find(({ id }) => id === selected);
    document.title = `${report.title} · ${edition?.label} | Project Dacia`;
    const anchor = window.location.hash.slice(1);
    if (anchor && window.scrollY === 0) document.getElementById(anchor)?.scrollIntoView();
  }, [report.title, selected]);

  function selectEdition(edition: ReportEditionId) {
    if (edition === selected) return;
    const url = new URL(window.location.href);
    if (edition === 'technical') url.searchParams.set('view', 'technical');
    else url.searchParams.delete('view');
    url.hash = '';
    window.history.pushState(null, '', url);
    setSelected(edition);
  }

  return <article className={`research-report report-example-${report.id}`}>
    <ReportCover report={report} treeHref={treeHref} />
    <EditionTabs selected={selected} onSelect={selectEdition} />
    {reportEditions.map((edition) => {
      const active = selected === edition.id;
      const guide = edition.id === 'guide';
      const contents = report.editions?.[edition.id] ?? { intro: report.summary, sections: report.sections };
      const linkedFollowUp = contents.sections.find(({ id }) => id === linkedSectionId);
      const externalComparison = contents.sections.find(({ id }) => id === externalSectionId);
      const notes = contents.sections.filter(({ id }) => id !== linkedSectionId && id !== externalSectionId);
      return <section
        className={`edition-panel edition-${edition.id}`}
        key={edition.id}
        id={`edition-panel-${edition.id}`}
        role="tabpanel"
        aria-labelledby={`edition-tab-${edition.id}`}
        hidden={!active}
        tabIndex={active ? 0 : -1}
      >
        {active && <>
          <EditionActions report={report} edition={edition} hasNotes={notes.length > 0}
            hasLinkedFollowUp={Boolean(linkedFollowUp)} hasExternalComparison={Boolean(externalComparison)} />
          {linkedFollowUp && <StudyComparison section={linkedFollowUp} />}
          {externalComparison && <StudyComparison section={externalComparison} />}
          {guide ? <GuideOverview report={report} intro={contents.intro} /> : <ReportMetrics report={report} intro={contents.intro} />}
          <ScenarioComparison comparisons={report.comparisons} guide={guide} note={report.comparison_note} />
          <ReportNotes sections={notes} guide={guide} />
        </>}
      </section>;
    })}
    <Reconstruction family={report.id} targetId={report.target_id} />
    <section className="research-section report-family" id="family-pedigree" aria-labelledby="family-title">
      <div className="research-section-heading">
        <h2 id="family-title">Family pedigree</h2>
        <p>Explore the parent–child links used in this study. Search for a person or switch to the relationship table.</p>
        <a href={treeHref}>Open full-page tree</a>
      </div>
      <Workspace pedigree={report.pedigree} initialPersonId={report.target_id} />
    </section>
    {report.sources.length > 0 && <section className="research-section report-sources" id="report-sources" aria-labelledby="report-sources-title">
      <div className="research-section-heading"><h2 id="report-sources-title">Sources</h2></div>
      <ul role="list">{report.sources.map(({ label, url }) => <li key={`${label}:${url}`}><a href={url}>{label}</a></li>)}</ul>
    </section>}
    <footer className="report-footer">
      <a href="/reports">All reports</a>
      <nav aria-label="Other reports">
        {reportExamples.filter(({ id }) => id !== report.id).map(({ id, name }) => <a key={id} href={reportHref(id, selected)}>
          Read the {name} report <span aria-hidden="true">→</span>
        </a>)}
      </nav>
    </footer>
  </article>;
}

type ReportState = { status: 'loading' | 'error' } | { status: 'ready'; report: ResearchReport };

export function ReportPage({ example, treeOnly = false }: { example: ReportExample; treeOnly?: boolean }) {
  const [state, setState] = useState<ReportState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    document.title = `${example.name} ${treeOnly ? 'family tree' : 'research report'} | Project Dacia`;
    loadReport(example.id, controller.signal)
      .then((report) => { if (!controller.signal.aborted) setState({ status: 'ready', report }); })
      .catch(() => { if (!controller.signal.aborted) setState({ status: 'error' }); });
    return () => controller.abort();
  }, [example, attempt, treeOnly]);

  if (state.status === 'ready') {
    if (!treeOnly) return <ReportContent report={state.report} />;
    return <Workspace pedigree={state.report.pedigree} initialPersonId={state.report.target_id}
      title={`${example.name} family tree`} reportHref={reportHref(example.id, currentEdition())} />;
  }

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
