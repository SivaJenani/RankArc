import QuestionContent, { matchingChoice } from './QuestionContent';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import client from '../api/client';
import AnswerKeyUpload from './AnswerKeyUpload';

interface AnswerRow {
  number: number;
  text: string;
  options: { label: string; text: string }[];
  saved: string;
  tick: string | null;
}
interface Review { questions: AnswerRow[]; fingerprint: string }

export default function MarkedAnswers({ paperId }: { paperId: number }) {
  const [review, setReview] = useState<Review | null>(null);
  const [mode, setMode] = useState<'review' | 'upload' | null>(null);
  const [answers, setAnswers] = useState<Record<number, string>>({});
  const [onlyUnanswered, setOnlyUnanswered] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [reload, setReload] = useState(0);
  const navigate = useNavigate();
  useEffect(() => {
    let active = true;
    client.get<Review>(`/api/papers/${paperId}/answer-key/review`).then(({ data }) => {
      if (!active) return;
      setReview(data);
      setAnswers(Object.fromEntries(data.questions.map(q => [q.number, q.saved])));
      setError('');
    }).catch(() => { if (active) setError('Could not load answers for review.'); });
    return () => { active = false; };
  }, [paperId, reload]);
  const marked = review?.questions.filter(q => q.tick && !q.saved) ?? [];
  const repeatedNumbers = review && new Set(review.questions.map(q => q.number)).size !== review.questions.length;
  const entries = Object.entries(answers).filter(([, label]) => label)
    .map(([number, label]) => ({ number: Number(number), label }));
  async function confirm() {
    if (!review || busy || !entries.length) return;
    setBusy(true);
    try {
      const { data } = await client.post(`/api/papers/${paperId}/answer-key/apply`, {
        entries, fingerprint: review.fingerprint, confirmed: true, reviewed_paper: true,
      });
      navigate(`/papers/${data.paper_id}/review`);
    } catch (e: any) {
      setError(e.response?.data?.detail || 'Could not save the reviewed answers.');
    } finally { setBusy(false); }
  }
  return <section className="rounded-2xl border border-fg/10 bg-card p-5 mb-4 space-y-3">
    <h2 className="font-bold text-lg">Review answers from the question paper</h2>
    {repeatedNumbers && <p>This paper repeats question numbers across sets. Use the pencil beside each question to edit its answer.</p>}
    {review && !repeatedNumbers && <>
      <p>{marked.length
        ? `I found possible ticks on ${marked.length} of ${review.questions.length} questions. Should I use the ticked options as answers?`
        : 'Would you like to upload an answer key or enter the answers yourself?'}</p>
      <div className="flex flex-wrap gap-3">
        {marked.length > 0 && <button type="button" disabled={busy} className="rounded-xl bg-accent text-onaccent px-4 py-2 font-bold" onClick={() => {
          setAnswers(current => ({ ...Object.fromEntries(marked.map(q => [q.number, q.tick!])),
            ...Object.fromEntries(Object.entries(current).filter(([, label]) => label)) }));
          setMode('review');
        }}>Yes, use the ticks</button>}
        <button type="button" disabled={busy} className="rounded-xl border border-fg/20 px-4 py-2" onClick={() => setMode('upload')}>Upload an answer key</button>
        <button type="button" disabled={busy} className="rounded-xl border border-fg/20 px-4 py-2" onClick={() => setMode('review')}>Edit answers myself</button>
      </div>
    </>}
    {(mode === 'upload' || repeatedNumbers || (!review && error)) && <AnswerKeyUpload paperId={paperId} />}
    {mode === 'review' && review && <>
      <p className="text-sm">{entries.length} of {review.questions.length} answers selected. Select an answer for every question to get a total score.</p>
      <label className="flex gap-2 items-center text-sm">
        <input type="checkbox" checked={onlyUnanswered} onChange={e => setOnlyUnanswered(e.target.checked)} />
        Show only unanswered questions
      </label>
      <div className="max-h-96 overflow-y-auto space-y-4">
        {review.questions.filter(q => !onlyUnanswered || !answers[q.number]).map(q => <div key={q.number} className="border-t border-fg/10 pt-3">
          <div className="text-sm font-semibold"><span>Question {q.number}</span><QuestionContent text={q.text} /></div>
          {q.tick && !q.saved && <p className="text-sm my-1">There may be a tick beside {q.tick}. Use this option as the answer?{' '}
            <button type="button" disabled={busy} className="font-bold text-accent" onClick={() =>
              setAnswers(current => ({ ...current, [q.number]: q.tick! }))}>Use {q.tick} as the answer</button>
          </p>}
          <select aria-label={`Answer for question ${q.number}`} disabled={busy} value={answers[q.number] || ''} className="mt-1 max-w-full rounded-lg border border-fg/20 p-2 bg-card text-fg" onChange={e =>
            setAnswers(current => ({ ...current, [q.number]: e.target.value }))}>
            <option value="">Leave unscored</option>
            {q.options.map(o => <option key={o.label} value={o.label}>{o.label}. {matchingChoice(q.text, o.text)}</option>)}
          </select>
        </div>)}
      </div>
      <button type="button" disabled={busy || !entries.length} onClick={confirm} className="rounded-xl bg-accent text-onaccent font-bold px-4 py-2 disabled:opacity-50">
        {busy ? 'Saving…' : `Confirm ${entries.length} answers and create a keyed copy`}
      </button>
    </>}
    {error && <div role="alert">{error} <button type="button" onClick={() => setReload(n => n+1)}>Reload answers</button></div>}
  </section>;
}
