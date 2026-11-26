import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getHistory } from '../api/attempts';
import { getPapers } from '../api/papers';
import SkeletonCards from '../components/SkeletonCard';
import type { AttemptHistory, Paper, PaperStatus } from '../types';
import './dashboard.css';

const labels: Record<PaperStatus, string> = {
  uploaded: 'Uploaded', uploading: 'Uploading', processing: 'Processing',
  needs_review: 'Needs review', ready: 'Ready', failed: 'Failed', archived: 'Archived',
};
const playable = (paper: Paper) => paper.status === 'ready' || paper.status === 'needs_review';
const date = (value: string) => new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' });

export default function Dashboard() {
  const [papers, setPapers] = useState<Paper[] | null>(null);
  const [attempts, setAttempts] = useState<AttemptHistory[] | null>(null);
  const [paperError, setPaperError] = useState(false);
  const [historyError, setHistoryError] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout>;
    async function load() {
      try {
        const data = await getPapers();
        if (!active) return;
        setPapers([...data].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)));
        setPaperError(false);
        if (data.some(p => ['processing', 'uploaded', 'uploading'].includes(p.status))) {
          timer = setTimeout(load, 5000);
        }
      } catch {
        if (active) setPaperError(true);
      } finally {
        if (active) setRefreshing(false);
      }
    }
    setRefreshing(true);
    load();
    return () => { active = false; clearTimeout(timer); };
  }, [refresh]);

  useEffect(() => {
    let active = true;
    getHistory().then(data => {
      if (active) {
        setAttempts(data.filter(a => a.submitted_at).sort((a, b) => Date.parse(b.submitted_at!) - Date.parse(a.submitted_at!)));
        setHistoryError(false);
      }
    }).catch(() => { if (active) setHistoryError(true); });
    return () => { active = false; };
  }, [refresh]);

  const next = papers?.find(playable);
  const scores = attempts?.flatMap(a => a.score !== null && a.total_questions > 0 ? [Math.round(100 * a.score / a.total_questions)] : []);
  const metrics = [
    ['Papers uploaded', papers?.length], ['Tests completed', attempts?.length],
    ['Best score', scores?.length ? Math.max(...scores) + '%' : null],
  ];

  return (
    <main className="practice-dashboard page-frame py-8 sm:py-10">
      <header className="flex flex-wrap justify-between items-center gap-3 mb-6">
        <h1>Practice dashboard</h1>
        <span className="text-xs font-semibold text-muted">{new Date().toLocaleDateString('en-IN', {weekday:'long', day:'numeric', month:'long'})}</span>
      </header>
      <section className="practice-banner">
        <div className="track-art" aria-hidden="true">{Array.from({length: 7}, (_, i) => <i key={i} style={{inset: i * 13}} />)}</div>
        <div className="relative max-w-lg">
          <p className="text-xs font-bold uppercase tracking-widest text-accent mb-3">Your next session</p>
          <h2>{next ? 'Start a mock test' : 'Build your practice library'}</h2>
          <p className="text-sm text-white/80 mt-3">{next ? next.title : 'Upload an exam paper to create your own timed mock test.'}</p>
          <Link className="practice-action mt-5" to={next ? '/papers/' + next.id + '/sets' : '/upload'}>{next ? 'Choose test set' : 'Upload a paper'} <span aria-hidden="true">→</span></Link>
        </div>
      </section>
      <dl className="practice-metrics">
        {metrics.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value ?? '—'}</dd></div>)}
      </dl>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] items-start">
        <section className="practice-panel">
          <header><h2>Paper library</h2><Link to="/upload" className="practice-link">+ Upload paper</Link></header>
          {paperError && <p className="practice-note" role="alert">Couldn’t refresh your papers.</p>}
          {papers === null && !paperError && <SkeletonCards count={1} />}
          {papers?.length === 0 && <p className="practice-note">Your uploaded papers will appear here.</p>}
          {papers?.map(p => <article className="practice-row" key={p.id}>
            <div className="flex flex-col sm:flex-row items-start justify-between gap-3">
              <div className="min-w-0"><h3 className="font-bold break-words">{p.title}</h3><p className="text-xs text-muted mt-1">{date(p.created_at)} · {p.question_count} questions</p></div>
              <span className={'practice-status ' + (playable(p) ? 'text-deeptext bg-accent/15' : 'text-muted bg-muted/10')}>{labels[p.status]}</span>
            </div>
            {playable(p) && <div className="flex flex-wrap gap-5 mt-4 text-sm font-semibold">
              <Link className="practice-link" to={'/papers/' + p.id + '/sets'}>Start test →</Link>
              <Link className="hover:underline" to={'/papers/' + p.id + '/review'}>View questions</Link>
            </div>}
          </article>)}
          <footer><button disabled={refreshing} onClick={() => setRefresh(r => r + 1)}>{refreshing ? 'Refreshing…' : '↻ Refresh dashboard'}</button></footer>
        </section>
        <section className="practice-panel">
          <header><h2>Recent results</h2><Link to="/history" className="practice-link">History →</Link></header>
          {historyError ? <p role="alert" className="practice-note">Couldn’t refresh your test results.</p> : attempts === null ? <p className="practice-note">Loading results…</p> : attempts.length === 0 ? <p className="practice-note">Finish a mock test to see your score here.</p> : null}
          {attempts?.slice(0, 3).map(a => <Link className="practice-row flex flex-wrap justify-between items-center gap-3 hover:bg-fg/5" key={a.id} to={'/results/' + a.id}>
            <div className="min-w-0"><p className="font-semibold break-words">{a.paper_title}</p><p className="text-xs text-muted mt-1">{date(a.submitted_at!)}</p></div>
            <strong className="text-deeptext whitespace-nowrap">{a.score ?? '—'} / {a.total_questions}</strong>
          </Link>)}
        </section>
      </div>
    </main>
  );
}
