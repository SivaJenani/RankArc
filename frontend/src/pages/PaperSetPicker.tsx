import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { getPaperMeta } from '../api/papers';
import { startAttempt } from '../api/attempts';
import { useTestStore } from '../store/testStore';
import type { PaperMeta } from '../types';

function formatDuration(minutes: number): string {
  if (minutes >= 60) {
    const h = Math.floor(minutes / 60);
    const m = minutes % 60;
    return m > 0 ? `${h}h ${m}m (${minutes} mins)` : `${h} Hour (${minutes} mins)`;
  }
  return `${minutes} minutes`;
}

export default function PaperSetPicker() {
  const { paperId } = useParams<{ paperId: string }>();
  const navigate = useNavigate();
  const { initTest } = useTestStore();

  const [meta, setMeta] = useState<PaperMeta | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState<string | null>(null);

  const numId = Number(paperId);

  useEffect(() => {
    if (!numId) return;
    getPaperMeta(numId)
      .then(setMeta)
      .catch(() => toast.error('Failed to load paper info.'))
      .finally(() => setLoading(false));
  }, [numId]);

  const handleStartSet = async (setLabel: string) => {
    setStarting(setLabel);
    try {
      const { attempt_id, questions, duration_seconds } = await startAttempt(numId, setLabel);
      initTest(attempt_id, questions, duration_seconds || questions.length * 60);
      navigate(`/test/${attempt_id}`);
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Failed to start test.');
      setStarting(null);
    }
  };

  const handleReview = () => navigate(`/papers/${numId}/review`);

  if (loading) {
    return (
      <div className="min-h-screen bg-page flex items-center justify-center">
        <div className="text-center space-y-4">
          <div className="w-16 h-16 mx-auto rounded-2xl bg-accent/20 flex items-center justify-center animate-pulse">
            <svg className="w-8 h-8 text-deeptext" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
          </div>
          <p className="text-fg font-bold">Analyzing exam paper and shifts…</p>
        </div>
      </div>
    );
  }

  if (!meta) {
    return (
      <div className="min-h-screen bg-page flex items-center justify-center">
        <div className="text-center bg-card p-8 rounded-3xl border border-fg/10 max-w-sm">
          <p className="text-fg font-bold">Could not load paper info.</p>
          <button
            onClick={() => navigate('/upload')}
            className="mt-4 px-4 py-2 bg-accent text-onaccent font-bold rounded-xl text-sm"
          >
            Back to Upload
          </button>
        </div>
      </div>
    );
  }

  const paperSetsCount = meta.paper_sets?.length || 1;
  const categories = meta.categories || [];

  return (
    <div className="min-h-screen bg-page text-fg page-frame py-10 font-sans">
      <div className="w-full space-y-6">

        {/* Paper title & banner */}
        {meta.syllabus_review && (
          <section className="bg-card border border-accent/40 rounded-2xl p-5 space-y-3">
            <h2 className="text-xl font-bold text-fg">Syllabus topic review</h2>
            {meta.syllabus_review.error ? <p role="alert" className="text-fg">{meta.syllabus_review.error}</p> : <>
            <p className="text-sm text-muted">{meta.syllabus_review.exam} · {meta.syllabus_review.filename} · {meta.syllabus_review.questions_checked} questions checked</p>
            <p className="text-sm text-muted">These keyword matches help you review topic coverage. Questions using different wording may be missed. Confirm coverage against your official syllabus.</p>
            {meta.syllabus_review.matched_topics.length ? <ul className="space-y-2">{meta.syllabus_review.matched_topics.map((match) => <li key={match.topic} className="text-sm">{match.topic} — {match.question_count} matching questions</li>)}</ul> : <p>No topic keyword matches were found. Review this paper manually against your syllabus.</p>}
            </>}
          </section>
        )}
        <div className="bg-nav text-invfg rounded-3xl p-4 sm:p-6 md:p-8 border-2 border-deeptext shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 right-0 w-64 h-64 bg-accent/10 rounded-full blur-3xl pointer-events-none" />

          <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-deep border border-accent/40 text-accent text-xs font-black uppercase tracking-wider">
                <span className="w-2 h-2 rounded-full bg-accent animate-ping" />
                Exam Paper Identified
              </div>
              <h1 className="text-2xl md:text-3xl font-black text-invfg tracking-tight">
                {meta.exam_title || meta.title}
              </h1>
              <p className="text-sm text-invfg/70 font-medium">
                {paperSetsCount > 1 ? "Multiple paper sets detected." : "One paper set is available. Review it before starting."}
              </p>
            </div>

            {/* Stats badges */}
            <div className="flex flex-wrap items-center gap-3">
              {meta.duration_minutes && (
                <div className="bg-deep/80 border border-accent/40 rounded-2xl px-4 py-3 flex items-center gap-3">
                  <div className="w-9 h-9 rounded-xl bg-accent flex items-center justify-center shrink-0">
                    <svg className="w-5 h-5 text-fg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                    </svg>
                  </div>
                  <div>
                    <p className="text-[10px] text-accent font-black uppercase tracking-wider">Exam Duration</p>
                    <p className="text-sm font-black text-white">{formatDuration(meta.duration_minutes)}</p>
                  </div>
                </div>
              )}

              <div className="bg-deep/80 border border-accent/40 rounded-2xl px-4 py-3 flex items-center gap-3">
                <div className="w-9 h-9 rounded-xl bg-accent flex items-center justify-center shrink-0">
                  <svg className="w-5 h-5 text-fg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                </div>
                <div>
                  <p className="text-[10px] text-accent font-black uppercase tracking-wider">Available Shifts</p>
                  <p className="text-sm font-black text-white">{paperSetsCount} Paper Sets</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        {meta.warnings?.length ? <aside className="bg-card border border-accent rounded-2xl p-5 space-y-2" aria-label="Extraction notes"><h2 className="text-lg font-bold text-fg">Review this extraction</h2>{meta.warnings.map((warning, i) => <p key={i} className="text-sm text-fg">{warning}</p>)}</aside> : null}
        {/* 1. Category Topics & Distribution Summary Table */}
        {categories.length > 0 && (
          <div className="bg-card rounded-3xl p-4 sm:p-6 md:p-8 border border-fg/10 shadow-lg">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="m-0 text-lg font-black text-fg tracking-tight flex items-center gap-2">
                  <span className="w-2.5 h-2.5 shrink-0 rounded-full bg-accent" />
                  Sections in this paper
                </h2>
                <p className="text-xs text-muted mt-0.5">
                  Printed section headings and their question ranges.
                </p>
              </div>
            </div>

            <div className="sm:hidden space-y-3" aria-label="Paper sections">
              {categories.map((cat, index) => (
                <article key={index} className="rounded-xl border border-fg/10 p-3">
                  <h3 className="font-bold text-fg leading-snug">{cat.name}</h3>
                  {paperSetsCount > 1 && cat.paper_set && <p className="text-sm text-muted">{cat.paper_set}</p>}
                  <dl className="mt-3 space-y-2 text-sm">
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted">Questions</dt>
                      <dd className="font-semibold whitespace-nowrap">{cat.q_start && cat.q_end ? `${cat.q_start}-${cat.q_end}` : 'See review'}</dd>
                    </div>
                    <div className="flex justify-between gap-3">
                      <dt className="text-muted">Total extracted</dt>
                      <dd className="font-bold text-deeptext whitespace-nowrap">{cat.count}</dd>
                    </div>
                  </dl>
                </article>
              ))}
              <div className="flex justify-between gap-3 rounded-xl bg-deep p-3 text-white text-sm font-bold">
                <span>Total questions</span>
                <span className="whitespace-nowrap">{categories.reduce((sum, cat) => sum + cat.count, 0)}</span>
              </div>
            </div>
            <div className="hidden sm:block overflow-x-auto rounded-2xl border border-fg/10">
              <table className="w-full min-w-[560px] text-left text-sm border-collapse">
                <thead>
                  <tr className="bg-nav text-invfg">
                    <th className="py-3.5 px-4 font-black text-xs uppercase tracking-wider">Section</th>
                    <th className="py-3.5 px-4 font-black text-xs uppercase tracking-wider text-center">Question Numbers</th>
                    <th className="py-3.5 px-4 font-black text-xs uppercase tracking-wider text-center">Extracted</th>
                    <th className="py-3.5 px-4 font-black text-xs uppercase tracking-wider text-right text-accent">
                      Total
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-fg/5 font-medium">
                  {categories.map((cat, idx) => (
                    <tr key={idx} className="hover:bg-accent/5 transition-colors">
                      <td className="py-3.5 px-4 font-bold text-fg flex items-center gap-2">
                        <span className="w-6 h-6 rounded-lg bg-deep/10 text-deeptext text-xs font-black flex items-center justify-center shrink-0">
                          {idx + 1}
                        </span>
                        {cat.name}
                        {paperSetsCount > 1 && cat.paper_set && <span className="text-xs text-muted">{cat.paper_set}</span>}
                      </td>
                      <td className="py-3.5 px-4 text-center font-semibold text-muted">
                        {cat.q_start && cat.q_end ? `${cat.q_start}-${cat.q_end}` : "See Review"}
                      </td>
                      <td className="py-3.5 px-4 text-center font-bold text-fg">
                        {cat.count}
                      </td>
                      <td className="py-3.5 px-4 text-right font-black text-deeptext">
                        {cat.count}
                      </td>
                    </tr>
                  ))}
                  {/* Total Row */}
                  <tr className="bg-deep text-white font-black text-sm">
                    <td className="py-4 px-4 text-accent font-black uppercase tracking-wider">
                      Total
                    </td>
                    <td className="py-4 px-4 text-center text-white">
                      1–{categories.reduce((acc, c) => acc + c.count, 0)}
                    </td>
                    <td className="py-4 px-4 text-center text-white font-black">
                      {categories.reduce((acc, c) => acc + c.count, 0)}
                    </td>
                    <td className="py-4 px-4 text-right text-accent font-black text-base">
                      {categories.reduce((acc, c) => acc + c.count, 0)}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 2. Exam Papers Identified & Shift Selection */}
        <div className="bg-card rounded-3xl p-4 sm:p-6 md:p-8 border border-fg/10 shadow-lg space-y-5">
          {!!meta.pending_verification && <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4 text-sm" role="alert">
            <p className="font-bold">{meta.pending_verification} OCR questions still need to be checked against the original PDF.</p>
            <button onClick={handleReview} className="mt-2 font-semibold underline">Review questions</button>
          </div>}
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 pb-2 border-b border-fg/10">
            <div>
              <h2 className="m-0 text-lg font-black text-fg tracking-tight flex items-center gap-2">
                <span className="w-2.5 h-2.5 shrink-0 rounded-full bg-accent" />
                Choose a test ({paperSetsCount} shifts)
              </h2>
              <p className="text-sm font-bold text-deeptext mt-1">
                Which exam shift would you like to take as your mock test?
              </p>
            </div>
            {meta.duration_minutes && (
              <span className="text-xs font-bold text-muted bg-page px-3 py-1.5 rounded-xl border border-fg/10">
                ⏱ {meta.duration_minutes} Mins Countdown Per Attempt
              </span>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
            {meta.paper_sets.map((ps, i) => (
              <div
                key={i}
                className="flex flex-col justify-between p-3 sm:p-5 rounded-2xl border-2 border-fg/10 bg-page/50 hover:border-accent hover:bg-accent/5 transition-all shadow-sm group"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-2xl bg-nav text-accent font-black flex items-center justify-center text-sm shadow-md shrink-0">
                      {i + 1}
                    </div>
                    <div>
                      <p className="font-black text-fg text-base leading-snug group-hover:text-deeptext">
                        {ps.label}
                      </p>
                      <p className="text-xs font-semibold text-muted mt-0.5">
                        {ps.q_count} Questions
                      </p>
                    </div>
                  </div>
                  <span className="text-[11px] font-black text-deeptext bg-accent/20 px-2.5 py-1 rounded-full border border-accent/40 shrink-0">
                    Shift {i + 1}
                  </span>
                </div>

                <div className="pt-3 border-t border-fg/5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <span className="text-xs text-muted font-semibold">
                    {meta.duration_minutes ? `⏱ ${meta.duration_minutes} min test` : '1 minute per question (default)'}
                  </span>
                  <button
                    onClick={() => handleStartSet(ps.label)}
                    disabled={starting !== null || !!meta.pending_verification}
                    className="w-full sm:w-auto justify-center px-5 py-2.5 bg-accent hover:bg-accenth text-onaccent font-black text-sm rounded-xl transition-all shadow-md hover:shadow-lg disabled:opacity-50 disabled:cursor-wait flex items-center gap-2"
                  >
                    {starting === ps.label ? (
                      <>
                        <svg className="w-4 h-4 animate-spin text-fg" fill="none" viewBox="0 0 24 24">
                          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                        </svg>
                        Loading Shift…
                      </>
                    ) : (
                      <>
                        Take Mock Test
                        <span className="text-lg leading-none">→</span>
                      </>
                    )}
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Bottom utility navigation */}
        <div className="flex flex-wrap items-center justify-between gap-4 pt-2">
          <button
            onClick={handleReview}
            className="w-full sm:w-auto px-5 py-3 border-2 border-fg/20 hover:border-deeptext text-fg font-bold rounded-2xl transition-colors text-sm bg-card shadow-sm"
          >
            Review All Questions in Paper
          </button>
          <button
            onClick={() => navigate('/upload')}
            className="w-full sm:w-auto px-5 py-3 border border-fg/15 hover:border-fg/30 text-muted font-semibold rounded-2xl transition-colors text-sm bg-card shadow-sm"
          >
            Upload Another Paper
          </button>
        </div>

      </div>
    </div>
  );
}
