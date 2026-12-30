import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Workspace } from './Workspace';
import { ReportIndex, ReportPage } from './Reports';
import { loadPedigree } from './pedigree';
import type { Pedigree } from './pedigree';
import { reportExamples } from './report';
import './styles.css';
import './reports.css';

type RequestState = { status: 'loading' | 'error' } | { status: 'ready'; pedigree: Pedigree };

function DemoTreePage() {
  const [state, setState] = useState<RequestState>({ status: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      setState({ status: 'error' });
      controller.abort();
    }, 10_000);

    loadPedigree(controller.signal)
      .then((pedigree) => { if (!controller.signal.aborted) setState({ status: 'ready', pedigree }); })
      .catch(() => { if (!controller.signal.aborted) setState({ status: 'error' }); })
      .finally(() => window.clearTimeout(timeout));

    return () => {
      window.clearTimeout(timeout);
      controller.abort();
    };
  }, [attempt]);

  function retry() {
    setState({ status: 'loading' });
    setAttempt((value) => value + 1);
  }

  if (state.status === 'ready') return <Workspace pedigree={state.pedigree} title="Family tree" />;
  return (
    <>
      <header className="page-heading"><h1>Family tree</h1></header>
      {state.status === 'loading' && (
        <section className="pane state-panel" role="status">
          <span className="loading-mark" aria-hidden="true" />
          <h2>Loading the pedigree</h2>
        </section>
      )}
      {state.status === 'error' && (
        <section className="pane state-panel" aria-labelledby="error-title">
          <div role="alert">
            <p className="state-mark" aria-hidden="true">!</p>
            <h2 id="error-title">Couldn’t load the pedigree</h2>
            <p>Check that the Project Dacia API is running, then try again.</p>
          </div>
          <button type="button" className="action-button" onClick={retry}>Try again</button>
        </section>
      )}
    </>
  );
}

function App() {
  const [navOpen, setNavOpen] = useState(false);
  const path = window.location.pathname.replace(/\/+$/, '') || '/';
  const example = reportExamples.find(({ id }) => path === `/reports/${id}`);
  const family = reportExamples.find(({ id }) => path === `/trees/${id}`);
  const reportIndex = path === '/reports';
  const demo = path === '/';

  return (
    <>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className={`topbar${demo || family ? ' tree-topbar' : ''}`}>
        <div className="page-width bar-content site-bar">
          <a className="brand site-brand" href="/">
            <picture className="brand-mark" aria-hidden="true">
              <source srcSet="/brand/logo-dark.svg" media="(prefers-color-scheme: dark)" />
              <img src="/brand/logo-light.svg" alt="" width="34" height="34" />
            </picture>
            <strong>Project Dacia</strong>
          </a>
          {(demo || family) && (
            <button
              type="button"
              className="site-menu-button"
              aria-controls="site-navigation"
              aria-expanded={navOpen}
              onClick={() => setNavOpen(!navOpen)}
            >
              Menu
            </button>
          )}
          <nav
            className="site-nav"
            id="site-navigation"
            data-open={navOpen}
            aria-label="Main navigation"
            onKeyDown={(event) => {
              if (event.key === 'Escape' && navOpen) {
                setNavOpen(false);
                document.querySelector<HTMLButtonElement>('.site-menu-button')?.focus();
              }
            }}
          >
            <a href="/" aria-current={demo ? 'page' : undefined}>Family tree</a>
            <a href="/reports" aria-current={reportIndex ? 'page' : example ? 'location' : undefined}>Research reports</a>
          </nav>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className={demo || family ? 'tree-page' : 'page-width'}>
        {demo && <DemoTreePage />}
        {reportIndex && <ReportIndex />}
        {example && <ReportPage example={example} />}
        {family && <ReportPage example={family} treeOnly />}
        {!demo && !reportIndex && !example && !family && (
          <section className="page-heading">
            <div>
              <h1>Page not found</h1>
              <p>Return to the <a href="/">family tree</a> or browse <a href="/reports">research reports</a>.</p>
            </div>
          </section>
        )}
      </main>
    </>
  );
}

const root = document.getElementById('root');
if (!root) throw new Error('Root element missing');
createRoot(root).render(<StrictMode><App /></StrictMode>);
