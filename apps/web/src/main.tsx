import { StrictMode, useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

type ApiHealth = 'checking' | 'reachable' | 'unavailable';

function App() {
  const [health, setHealth] = useState<ApiHealth>('checking');
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/healthz', { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) throw new Error('Unhealthy API');
        const result = await response.json() as { status?: string; mode?: string };
        if (result.status !== 'ok' || result.mode !== 'synthetic-development') {
          throw new Error('Unexpected API mode');
        }
        setHealth('reachable');
      })
      .catch(() => {
        if (!controller.signal.aborted) setHealth('unavailable');
      });
    return () => controller.abort();
  }, []);

  return (
    <main>
      <header>
        <p className="eyebrow">Genetic genealogy · Development preview</p>
        <h1>Project Dacia</h1>
        <p>Reconstructing the past. Preserving our heritage.</p>
      </header>
      <section aria-labelledby="status">
        <h2 id="status">Foundation status</h2>
        <p role="status">API liveness: {health}</p>
        <p>G0 architecture approval pending. No DNA uploads, matching, inference or sample data are enabled.</p>
      </section>
    </main>
  );
}

const root = document.getElementById('root');
if (!root) throw new Error('Root element missing');
createRoot(root).render(<StrictMode><App /></StrictMode>);
