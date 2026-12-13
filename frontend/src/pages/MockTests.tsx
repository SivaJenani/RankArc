import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getPapers } from '../api/papers';
import type { Paper } from '../types';

const statusLabel: Record<string, string> = {
  ready: 'Ready to start',
  processing: 'Reading your paper',
  uploading: 'Uploading',
  failed: 'Could not read this paper',
};

export default function MockTests() {
  const [papers, setPapers] = useState<Paper[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getPapers()
      .then(setPapers)
      .catch(() => setPapers([]))
      .finally(() => setLoading(false));
  }, []);

  const ready = papers.filter((p) => p.status === 'ready');
  const others = papers.filter((p) => p.status !== 'ready');

  return (
    <div className="page-frame py-8 max-w-5xl">
      <div className="flex flex-wrap items-end justify-between gap-3 mb-6">
        <div>
          <h1 className="text-2xl font-extrabold text-invfg">Mock Tests</h1>
          <p className="text-muted text-sm mt-1">Upload a paper here, then start it as a timed test.</p>
        </div>
        <Link
          to="/upload"
          className="inline-flex items-center gap-2 bg-accent hover:bg-accenth text-onaccent px-4 py-2.5 rounded-xl text-sm font-bold transition-colors"
        >
          Upload paper
        </Link>
      </div>

      <div className="bg-nav border border-invfg/10 rounded-2xl p-5 mb-6">
        <p className="text-invfg font-bold text-sm">Ready tests</p>
        <p className="text-muted text-xs mt-1">Papers already read and waiting for you.</p>
        {loading ? (
          <p className="text-muted text-sm mt-4">Loading...</p>
        ) : ready.length === 0 ? (
          <p className="text-muted text-sm mt-4">No ready tests yet. Upload a paper to create one.</p>
        ) : (
          <ul className="mt-4 flex flex-col gap-2">
            {ready.map((p) => (
              <li key={p.id} className="flex items-center justify-between gap-3 bg-invfg/5 rounded-xl px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="text-invfg text-sm font-semibold" style={{display:'-webkit-box',WebkitLineClamp:2,WebkitBoxOrient:'vertical',overflow:'hidden'}}>{p.title || p.filename}</p>
                  <p className="text-muted text-xs mt-0.5">{p.question_count} questions</p>
                </div>
                <Link
                  to={`/papers/${p.id}/sets`}
                  className="shrink-0 bg-accent/15 text-accent border border-accent/40 px-3 py-1.5 rounded-lg text-xs font-bold hover:bg-accent/25 transition-colors"
                >
                  Start test
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>

      {others.length > 0 && (
        <div className="bg-nav border border-invfg/10 rounded-2xl p-5">
          <p className="text-invfg font-bold text-sm">Still being read</p>
          <ul className="mt-3 flex flex-col gap-2">
            {others.map((p) => (
              <li key={p.id} className="flex items-center justify-between gap-3 bg-invfg/5 rounded-xl px-4 py-3">
                <p className="text-invfg text-sm truncate">{p.title || p.filename}</p>
                <span className="text-muted text-xs shrink-0">{statusLabel[p.status] ?? p.status}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
