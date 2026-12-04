import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { getProfile, saveProfile } from '../api/profile';
import { useAuthStore } from '../store/authStore';
import { EXAM_GROUPS, isListedExam } from '../constants/exams';

export default function Profile() {
  const user = useAuthStore((state) => state.user);
  const [exam, setExam] = useState('');
  const [customExam, setCustomExam] = useState('');
  const [savedExam, setSavedExam] = useState('');
  const [filename, setFilename] = useState<string | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [syllabusMode, setSyllabusMode] = useState('file');
  const [syllabusText, setSyllabusText] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const fileInput = useRef<HTMLInputElement>(null);
  useEffect(() => {
    getProfile().then((profile) => {
      setExam(!profile.exam || isListedExam(profile.exam) ? profile.exam : 'Other');
      setCustomExam(profile.exam);
      setSavedExam(profile.exam);
      setFilename(profile.syllabus_filename);
    }).catch(() => setError('Could not load your profile. Refresh to try again.'))
      .finally(() => setLoading(false));
  }, []);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      const profile = await saveProfile(exam, customExam.trim(), syllabusMode === 'file' ? file : null,
        syllabusMode === 'text' ? syllabusText : undefined);
      setSavedExam(profile.exam);
      setFilename(profile.syllabus_filename);
      setFile(null);
      if (fileInput.current) fileInput.current.value = '';
      toast.success('Profile saved');
    } catch (err: any) {
      toast.error(err?.response?.data?.detail || 'Could not save your profile. Try again.');
    } finally {
      setSaving(false);
    }
  }

  const inputClass = 'w-full rounded-xl border border-fg/20 bg-card px-4 py-3 text-fg focus:outline-none focus:ring-2 focus:ring-accent';
  const selectedExam = exam === 'Other' ? customExam.trim() : exam;
  return (
    <main className="min-h-screen bg-page text-fg page-frame py-8">
      <div className="max-w-2xl mx-auto space-y-6">
        <header><h1 className="text-3xl font-bold">Profile settings</h1><p className="text-muted mt-2">{user?.name} {user?.email && `· ${user.email}`}</p></header>
        {loading ? <p role="status">Loading profile…</p> : error ? <p role="alert">{error}</p> : (
          <form onSubmit={submit} className="rounded-3xl border border-fg/10 bg-card p-6 space-y-6">
            <fieldset disabled={saving} className="space-y-6">
              <div>
                <label htmlFor="aspirant-exam" className="block font-semibold mb-2">Which exam are you preparing for?</label>
                <select id="aspirant-exam" className={inputClass} value={exam} onChange={(event) => setExam(event.target.value)} required>
                  <option value="">Choose your target exam</option>
                  {EXAM_GROUPS.map((group) => (
                    <optgroup key={group.label} label={group.label}>
                      {group.exams.map((name) => <option key={name} value={name}>{name}</option>)}
                    </optgroup>
                  ))}
                  <option value="Other">Other exam (enter name)</option>
                </select>
              </div>
              {exam === 'Other' && <div><label htmlFor="aspirant-custom" className="block font-semibold mb-2">Exam name</label><input id="aspirant-custom" className={inputClass} value={customExam} onChange={(event) => setCustomExam(event.target.value)} minLength={2} maxLength={120} required /></div>}
              <div>
                <label htmlFor="syllabus" className="block font-semibold mb-2">Official exam syllabus</label>
                <p className="text-sm text-muted mb-3">Upload or paste the syllabus published by your exam authority. Include subject names and their topics; a syllabus title is optional. Files: PDF, DOCX or TXT, up to 10 MB.</p>
                <div className="flex gap-4 mb-3">
                  <label><input type="radio" name="syllabus-mode" value="file" checked={syllabusMode === 'file'} onChange={() => setSyllabusMode('file')} /> Upload file</label>
                  <label><input type="radio" name="syllabus-mode" value="text" checked={syllabusMode === 'text'} onChange={() => setSyllabusMode('text')} /> Type or paste text</label>
                </div>
                {syllabusMode === 'text' ? <div>
                  <label htmlFor="syllabus-text" className="block mb-2">Syllabus text</label>
                  <textarea id="syllabus-text" className={inputClass} rows={10} value={syllabusText} onChange={(event) => setSyllabusText(event.target.value)} required minLength={40} maxLength={500000} placeholder={'SSC syllabus\nGeneral Intelligence and Reasoning\nAnalogies, classification, series\nQuantitative Aptitude\nPercentages, algebra, geometry'} />
                </div> : <input ref={fileInput} id="syllabus" type="file" accept=".pdf,.docx,.txt" className={inputClass} onChange={(event) => {
                  const selected = event.target.files?.[0] || null;
                  if (selected && (selected.size === 0 || selected.size > 10 * 1024 * 1024)) {
                    toast.error('Choose a nonempty syllabus under 10 MB.');
                    event.target.value = '';
                    setFile(null);
                    return;
                  }
                  setFile(selected);
                }} />}
                {filename && <p className="mt-3 text-sm">Saved syllabus for {savedExam} · {filename}</p>}
                {savedExam && selectedExam !== savedExam && <p className="mt-3 text-sm text-muted">Saving a different target exam clears the previous syllabus. Upload the syllabus for your new exam.</p>}
              </div>
              <button disabled={!selectedExam || saving} className="rounded-xl bg-accent text-onaccent px-5 py-3 font-bold disabled:opacity-50">{saving ? 'Saving profile…' : 'Save profile'}</button>
            </fieldset>
          </form>
        )}
        <Link to="/upload" className="text-deeptext font-semibold">Upload a question paper →</Link>
      </div>
    </main>
  );
}
