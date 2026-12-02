import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Workspace } from './Workspace';
import { loadPedigree } from './pedigree';
import type { Pedigree } from './pedigree';
import './styles.css';

type RequestState = { status: 'loading' | 'error' } | { status: 'ready'; pedigree: Pedigree };

function App() {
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

  return <>
    <a className="skip-link" href="#main-content">Skip to content</a>
    <header className="topbar">
      <div className="page-width bar-content">
        <div className="brand"><div className="brand-mark" aria-hidden="true"><span className="icon icon-tree" /></div><strong>Project Dacia</strong></div>
        <p className="demo-badge"><span aria-hidden="true" /> Synthetic preview</p>
      </div>
    </header>
    <main id="main-content" tabIndex={-1} className="page-width">
      <header className="page-heading">
        <div>
          <h1>Family tree</h1>
          <p>Browse the example pedigree and trace connections between profiles.</p>
        </div>
        {state.status === 'ready' && <dl className="dataset-summary">
          <div><dt>Profiles</dt><dd>{state.pedigree.persons.length}</dd></div>
          <div><dt>Relationships</dt><dd>{state.pedigree.relationships.length}</dd></div>
        </dl>}
      </header>
      {state.status === 'loading' && <section className="pane state-panel" role="status">
        <span className="loading-mark" aria-hidden="true" />
        <h2>Loading the pedigree</h2>
      </section>}
      {state.status === 'error' && <section className="pane state-panel" aria-labelledby="error-title">
        <div role="alert">
          <p className="state-mark" aria-hidden="true">!</p>
          <h2 id="error-title">Couldn’t load the pedigree</h2>
          <p>Check that the Project Dacia API is running, then try again.</p>
        </div>
        <button type="button" className="action-button" onClick={retry}>Try again</button>
      </section>}
      {state.status === 'ready' && <Workspace pedigree={state.pedigree} />}
      <footer className="page-footer"><span>Read-only workspace</span>{state.status === 'ready' && <span>{state.pedigree.schema}</span>}</footer>
    </main>
  </>;
}

const root = document.getElementById('root');
if (!root) throw new Error('Root element missing');
createRoot(root).render(<StrictMode><App /></StrictMode>);
