import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import ThemeToggle from '../components/ThemeToggle';
import { getHistory } from '../api/attempts';
import { getPapers } from '../api/papers';
import SkeletonCards from '../components/SkeletonCard';
import type { AttemptHistory, Paper, PaperStatus } from '../types';
import { useAuthStore } from '../store/authStore';
import { DEMO_MODE } from '../api/demo';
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

  const [range, setRange] = useState<5 | 10>(5);
  const [search, setSearch] = useState('');
  const [menu, setMenu] = useState(false);
  const user = useAuthStore(a => a.user);
  const logout = useAuthStore(a => a.logout);
  const navigate = useNavigate();
  const next = papers?.find(p => p.status === 'ready');
  const review = papers?.find(p => p.status === 'needs_review');
  const available = papers?.filter(p => p.status === 'ready').length;
  const filtered = papers?.filter(p => p.title.toLowerCase().includes(search.trim().toLowerCase()));
  const scoreOf = (a: AttemptHistory) => a.score !== null && a.total_questions > 0 ? Math.round(100 * a.score / a.total_questions) : null;
  const scored = attempts?.flatMap(a => {
    const pct = scoreOf(a);
    return pct === null || pct < 0 || pct > 100 ? [] : [{ pct, id: a.id, on: a.submitted_at }];
  }) ?? [];
  const series = scored.slice(0, range).reverse();
  const chartPoints = series.map((a, i) => [series.length === 1 ? 50 : 100 * i / (series.length - 1), 100 - a.pct]);
  const line = chartPoints.map(([x, y]) => `${x},${y}`).join(' ');
  const stats = [
    {label:'Papers uploaded', value:papers?.length, icon:'papers', detail:available === undefined ? 'Your paper library' : `${available} ready to start`},
    {label:'Tests completed', value:attempts?.length, icon:'clock', detail:'Across all papers'},
    {label:'Best score', value:scored.length ? `${Math.max(...scored.map(a => a.pct))}%` : null, icon:'trend', detail:'Scored mock tests'},
  ];
  const navGroups = [
    { title:'Practice', rows:[['Dashboard','/dashboard','grid'], ['Mock Tests','#mock-tests','play'], ['History','/history','clock'], ['Battle','/battle','battle']] },
    { title:'Account', rows:[['Profile settings','/profile','user']] },
  ];

  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setMenu(false); };
    window.addEventListener('keydown', close);
    return () => window.removeEventListener('keydown', close);
  }, []);

  return <div className="arc-dash">
    {!DEMO_MODE && <>
      {menu && <button type="button" className="arc-scrim" aria-label="Close navigation" onClick={() => setMenu(false)} />}
      <aside id="arc-navigation" className={'arc-rail' + (menu ? ' is-open' : '')}>
        <Link className="arc-brand" to="/" aria-label="RankArc home"><span className="arc-mark">R</span>RankArc</Link>
        <nav aria-label="RankArc navigation">
          {navGroups.map(g => <div className="arc-nav-group" key={g.title}>
            <p>{g.title}</p>
            {g.rows.map(([label, to, icon]) => to.startsWith('#')
              ? <a key={to} href={to} onClick={() => setMenu(false)}><DashIcon name={icon}/>{label}<span className="arc-chevron">›</span></a>
              : <Link key={to} to={to} onClick={() => setMenu(false)} aria-current={to === '/dashboard' ? 'page' : undefined}><DashIcon name={icon}/>{label}<span className="arc-chevron">›</span></Link>)}
          </div>)}
        </nav>
        <button type="button" className="arc-logout" onClick={() => { logout(); navigate('/login'); }}><DashIcon name="logout"/> Logout</button>
      </aside>
    </>}
    <div className="arc-work">
      <div className="arc-top">
        {!DEMO_MODE && <button type="button" className="arc-menu" aria-expanded={menu} aria-controls="arc-navigation" aria-label={menu ? 'Close menu' : 'Open menu'} onClick={() => setMenu(!menu)}><DashIcon name="menu"/></button>}
        <form className="arc-search" role="search" onSubmit={event => { event.preventDefault(); document.getElementById('paper-library')?.scrollIntoView({block:'start'}); }}><DashIcon name="search"/><input type="search" aria-label="Search your papers" placeholder="Search your papers…" value={search} onChange={event => setSearch(event.target.value)} /></form>
        <div className="arc-top-end">
          {!DEMO_MODE && <span className="arc-theme"><ThemeToggle/></span>}
          {!DEMO_MODE && <Link className="arc-profile" to="/profile" aria-label="Profile settings"><span className="arc-avatar"><DashIcon name="user"/></span><span className="arc-who"><b>{user?.name || 'My profile'}</b>{user?.email && <small>{user.email}</small>}</span></Link>}
        </div>
      </div>
      <main className="arc-content">
        <header className="arc-intro"><div><p>YOUR PRACTICE</p><h1>Dashboard</h1><div>Start mock tests and track your scores.</div></div><Link className="arc-outline" to="/upload">+ Upload paper</Link></header>
        <dl className="practice-metrics arc-stats" aria-label="Practice overview">{stats.map(m => <div key={m.label} className="arc-card"><span className="arc-stat-icon"><DashIcon name={m.icon}/></span><dt>{m.label}</dt><dd>{m.value ?? '—'}</dd><p>{m.detail}</p></div>)}</dl>
        <div className="arc-feature">
          <section className="arc-card arc-chart" aria-labelledby="arc-chart-title">
            <header><div><h2 id="arc-chart-title">Score trend</h2><p>Percentage across scored mock tests</p></div><div className="arc-range" role="group" aria-label="Score trend range">{([5,10] as const).map(n => <button key={n} type="button" aria-pressed={range === n} onClick={() => setRange(n)}>Last {n}</button>)}</div></header>
            {series.length ? <>
              <div className="arc-chart-wrap" role="img" aria-label={`Score trend, oldest to newest: ${series.map(a => `${a.pct}%`).join(', ')}`}>
                <div className="arc-axis" aria-hidden="true"><span>100%</span><span>75%</span><span>50%</span><span>25%</span><span>0%</span></div>
                <div className="arc-plot" aria-hidden="true">
                  <svg viewBox="0 0 100 100" preserveAspectRatio="none"><defs><linearGradient id="arc-score-fade" x1="0" x2="0" y1="0" y2="1"><stop className="arc-fade-a" offset="0"/><stop className="arc-fade-b" offset="1"/></linearGradient></defs>{chartPoints.length > 1 && <><polygon points={`0,100 ${line} 100,100`} fill="url(#arc-score-fade)"/><polyline className="arc-line" points={line}/></>}</svg>
                  {chartPoints.map(([x,y], i) => <span key={series[i].id} className="arc-point" style={{left:`${x}%`,top:`${y}%`}} />)}
                </div>
              </div>
              <div className="arc-chart-labels"><span>{series[0].on ? date(series[0].on) : ''}</span><span>{series.length === 1 ? 'Latest' : series[series.length - 1].on ? date(series[series.length - 1].on as string) : ''}</span></div>
            </> : <p className="arc-empty">{historyError ? 'Couldn’t load your scores.' : attempts === null ? 'Loading scores…' : 'Finish a scored mock test to see your trend.'}</p>}
          </section>
          <section id="mock-tests" className="practice-next arc-card" aria-labelledby="arc-next-title">
            <span className="arc-stat-icon"><DashIcon name="play"/></span><p className="arc-kicker">MOCK TESTS</p>
            <h2 id="arc-next-title">Start a mock test</h2>
            <p>{next ? next.title : review ? 'Review your paper before starting a test.' : papers === null ? 'Checking your papers…' : 'Upload a paper or check its status below.'}</p>
            {next && <div className="arc-next-meta">{next.question_count} questions <span>Ready</span></div>}
            {next ? <Link className="arc-button" to={'/papers/' + next.id + '/sets'}>Choose test set <span>→</span></Link> : review ? <Link className="arc-button" to={'/papers/' + review.id + '/review'}>Review paper <span>→</span></Link> : papers !== null ? <Link className="arc-button" to="/upload">Upload a paper <span>→</span></Link> : null}
          </section>
        </div>
        <div className="arc-lower">
          <section className="practice-panel arc-card arc-library" id="paper-library" aria-labelledby="arc-library-title">
            <header><div><h2 id="arc-library-title">Paper library</h2><p>Uploaded papers and their status</p></div><button type="button" className="arc-text" disabled={refreshing} onClick={() => setRefresh(r => r + 1)}>{refreshing ? 'Refreshing…' : 'Refresh'}</button></header>
            {paperError && <p role="alert" className="arc-empty">Couldn’t refresh your papers.</p>}
            {papers === null && !paperError && <SkeletonCards count={1}/>}
            {filtered?.length === 0 && <p className="arc-empty">{search.trim() ? 'No papers match that search.' : 'Your uploaded papers will appear here.'}</p>}
            {filtered?.map(p => <article className="arc-row" key={p.id}>
              <div><h3>{p.title}</h3><p>{date(p.created_at)}{p.question_count > 0 ? ` · ${p.question_count} questions` : ''}</p></div>
              <span className="practice-status" data-status={p.status}>{labels[p.status]}</span>
              {playable(p) && <div className="arc-row-actions"><Link to={'/papers/' + p.id + '/sets'}>Start test</Link><Link to={'/papers/' + p.id + '/review'}>{p.status === 'needs_review' ? 'Review questions' : 'View questions'}</Link></div>}
            </article>)}
          </section>
          <section className="arc-card arc-results" aria-labelledby="arc-results-title">
            <header><div><h2 id="arc-results-title">Recent scores</h2><p>Latest completed tests</p></div><Link className="arc-text" to="/history">History →</Link></header>
            {historyError ? <p role="alert" className="arc-empty">Couldn’t refresh your test results.</p> : !attempts?.length ? <p className="arc-empty">{attempts === null ? 'Loading results…' : 'Finish a mock test to see your score here.'}</p> : null}
            {attempts?.slice(0,3).map(a => <Link className="arc-row" key={a.id} to={'/results/' + a.id}><div><h3>{a.paper_title}</h3><p>{date(a.submitted_at!)}</p></div><strong>{a.score ?? '—'} / {a.total_questions}</strong></Link>)}
          </section>
        </div>
      </main>
    </div>
  </div>;
}

function DashIcon({ name }: { name: string }) {
  const paths: Record<string, string> = {
    grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z', play:'m8 5 11 7-11 7V5Z', clock:'M12 7v5l3 2 M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z', battle:'m3 3 5 1 10 10-4 4L4 8 3 3Z M21 3l-5 1-3 3 M3 21l5-5 M16 16l5 5 M19 13l-6 6', user:'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0Z M4 21a8 8 0 0 1 16 0', logout:'M10 4H4v16h6 M9 12h12m-4-4 4 4-4 4', menu:'M4 6h16M4 12h16M4 18h16', search:'m21 21-4.5-4.5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Z', papers:'M7 3h7l4 4v14H7z M14 3v5h4 M10 12h5 M10 16h5', trend:'m3 17 6-6 4 4 7-8 M15 7h5v5',
  };
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;
}
