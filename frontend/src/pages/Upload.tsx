import { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import UploadZone from '../components/UploadZone';
import GuestNotice from '../components/GuestNotice';
import { uploadPaper, getPaperStatus } from '../api/papers';
import { useAuthStore } from '../store/authStore';
import { EXAM_GROUPS } from '../constants/exams';
import './arc-bridge.css';

const STUCK_TIMEOUT_MS = 1_800_000; // 30 min without progress: note it, keep polling

export default function Upload() {
  const token = useAuthStore((s) => s.token);
  const guest = !token;
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState('');
  const [examType, setExamType] = useState('');
  const [customExam, setCustomExam] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [loadedBytes, setLoadedBytes] = useState(0);
  const [totalBytes, setTotalBytes] = useState(0);

  const [paperId, setPaperId] = useState<number | null>(null);
  const [pollingStatus, setPollingStatus] = useState<string | null>(null);
  const [processingProgress, setProcessingProgress] = useState(10);
  const [processingStep, setProcessingStep] = useState('Initializing paper parser…');
  const [stuckError, setStuckError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [examValidation, setExamValidation] = useState<{ selected_exam: string; detected_exam: string | null; probable: boolean } | null>(null);

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const lastProgressRef = useRef<number>(0);
  const lastProgressTimeRef = useRef<number>(Date.now());
  const navigate = useNavigate();

  const resetToUploadForm = useCallback(() => {
    if (intervalRef.current) clearInterval(intervalRef.current);
    setPaperId(null);
    setExamValidation(null);
    setPollingStatus(null);
    setProcessingProgress(10);
    setProcessingStep('Initializing paper parser…');
    setStuckError(null);
    setUploadProgress(0);
    setFile(null);
    setTitle('');
  }, []);

  // Poll for status after upload
  useEffect(() => {
    if (!paperId) return;

    lastProgressRef.current = 0;
    lastProgressTimeRef.current = Date.now();
    setStuckError(null);

    intervalRef.current = setInterval(async () => {
      try {
        const res = await getPaperStatus(paperId);
        setPollingStatus(res.status);

        const newProgress = typeof res.progress === 'number' ? res.progress : 0;

        // Track progress changes to detect stuck state
        if (newProgress > lastProgressRef.current) {
          lastProgressRef.current = newProgress;
          lastProgressTimeRef.current = Date.now();
          setStuckError(null);
        } else if (Date.now() - lastProgressTimeRef.current > STUCK_TIMEOUT_MS) {
          // A long paper moves one page at a time; say so and keep polling. The
          // server decides whether the paper failed, not this timer.
          setStuckError('Still working: this paper is long, so each page takes a while. Leave this tab open.');
        }

        setProcessingProgress(newProgress);
        if (res.step) setProcessingStep(res.step);

        if (res.status === 'ready' || res.status === 'needs_review') {
          clearInterval(intervalRef.current!);
          setProcessingProgress(100);
          if (res.status === 'needs_review') {
            toast.success('Paper extracted. Check its questions against the PDF.');
            navigate(`/papers/${paperId}/review`);
          } else {
            toast.success('Paper is ready!');
            navigate(`/papers/${paperId}/sets`);
          }
        } else if (res.status === 'failed') {
          clearInterval(intervalRef.current!);
          const errMsg = res.step || 'Processing failed. Please try uploading again.';
          setExamValidation(res.exam_validation || null);
          setStuckError(errMsg);
          toast.error(errMsg);
        }
      } catch {
        if (Date.now() - lastProgressTimeRef.current > STUCK_TIMEOUT_MS) {
          clearInterval(intervalRef.current!);
          setStuckError('Cannot reach the processing server. Your upload may still be processing. Check My Papers before uploading again.');
          setPollingStatus('failed');
        }
      }
    }, 3000);

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [paperId, navigate]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (guest) {
      navigate('/login');
      return;
    }
    setFormError(null);
    if (!file) {
      toast.error('Please select a file first.');
      return;
    }
    if (!title.trim()) {
      toast.error('Please enter a title for this paper.');
      return;
    }

    setUploading(true);
    setUploadProgress(0);
    setLoadedBytes(0);
    setTotalBytes(file.size);
    setStuckError(null);

    try {
      const paper = await uploadPaper(
        file,
        title.trim(),
        examType,
        customExam.trim(),
        (pct, loaded, total) => {
          setUploadProgress(pct);
          setLoadedBytes(loaded);
          setTotalBytes(total);
        }
      );
      setUploadProgress(100);
      toast.success('File uploaded! Processing your paper…');
      setPaperId(paper.id);
      setPollingStatus('processing');
      setProcessingProgress(10);
      setProcessingStep('Extracting document text…');
    } catch (err: any) {
      const msg = err?.response?.data?.detail || err?.message || 'Upload failed. Try again.';
      // 409 means this account already has this exact paper; show that instead of a generic failure.
      if (err?.response?.status === 409) setFormError(msg);
      toast.error(msg);
    } finally {
      setUploading(false);
    }
  };

  if (pollingStatus) {
    const isFailed = pollingStatus === 'failed' || !!stuckError;
    const failureTitle = examValidation
      ? (examValidation.detected_exam ? 'Exam selection mismatch' : 'Check your exam selection')
      : 'Processing Failed';

    return (
      <div className="min-h-screen bg-page flex items-center justify-center px-4">
        <div className="text-center max-w-md w-full">
          <div className={`w-20 h-20 mx-auto mb-6 bg-nav rounded-3xl flex items-center justify-center border border-deeptext shadow-xl`}>
            {isFailed ? (
              <svg className="w-10 h-10 text-red-500" fill="none" viewBox="0 0 24 24">
                <path stroke="currentColor" strokeWidth="2" strokeLinecap="round" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
            ) : (
              <svg className="w-10 h-10 text-accent animate-spin" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
              </svg>
            )}
          </div>

          <h2 className="text-2xl font-black text-fg">
            {isFailed ? failureTitle : 'Processing Exam Paper…'}
          </h2>
          <p className="text-muted mt-1 text-sm font-medium">
            {isFailed
              ? (examValidation ? 'Please check the paper and your selected exam.' : 'Something went wrong during processing.')
              : 'Extracting exam sections, questions, and options'}
          </p>

          {/* Progress card */}
          <div className="mt-6 bg-card/95 border border-fg/10 rounded-3xl p-4 sm:p-6 shadow-xl space-y-4">
            {isFailed ? (
              <>
                <p className="text-sm text-fg font-semibold text-left leading-relaxed" role="alert">
                  {stuckError || 'Processing failed. Please try uploading again.'}
                </p>
                <button
                  onClick={resetToUploadForm}
                  className="w-full py-3 bg-accent hover:bg-accenth text-onaccent font-black rounded-xl transition-all shadow-md"
                >
                  {examValidation ? 'Change exam or paper' : '← Try Again'}
                </button>
              </>
            ) : (
              <>
                <div className="flex justify-between items-center gap-2">
                  <span className="text-xs font-bold text-fg text-left line-clamp-1 flex-1">
                    {processingStep}
                  </span>
                  <span className="text-xl font-black text-accent shrink-0">
                    {processingProgress}%
                  </span>
                </div>

                <div className="h-3.5 bg-nav/10 rounded-full overflow-hidden p-0.5 border border-fg/5">
                  <div
                    className="h-full bg-accent rounded-full transition-all duration-500 ease-out"
                    style={{ width: `${processingProgress}%` }}
                  />
                </div>

                <div className="flex justify-between items-center text-[11px] text-muted font-semibold">
                  <span className="capitalize">Status: {pollingStatus}</span>
                  <span>{processingProgress}% complete</span>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100dvh-65px)] bg-page page-frame py-6">
      <div className="mx-auto w-full max-w-[820px]">
        {guest && <GuestNotice what="upload a paper" />}
        {guest && (
          <p className="mb-5 text-[13px] font-medium text-muted">
            Guest browsing only: nothing is uploaded, stored or processed until you sign in.
          </p>
        )}
        <div className="mb-5">
          <h1 className="text-[26px] font-extrabold text-fg tracking-tight">Upload Paper</h1>
          <p className="text-[13px] text-muted mt-1">Upload a PDF or DOCX of your exam paper</p>
        </div>

        <form onSubmit={handleSubmit} className="bg-card border border-fg/10 rounded-[10px] p-4 sm:p-5 shadow-none space-y-4">
          {/* Title */}
          <div>
            <label className="block text-[13px] font-semibold text-fg mb-1.5">
              Paper Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. SSC CGL 2026 — Combined Papers"
              className="w-full px-3 py-2.5 rounded-lg border border-fg/20 bg-card focus:outline-none focus:ring-2 focus:ring-accent text-fg placeholder-muted/50"
              disabled={uploading}
            />
          </div>

          {/* Upload Zone */}
          <div>
            <label className="block text-[13px] font-semibold text-fg mb-1.5">
              File
            </label>
            <UploadZone
              onFileSelect={(selected) => {
                setFile(selected);
                if (!title) {
                  const rawName = selected.name.replace(/\.[^/.]+$/, '');
                  setTitle(rawName);
                }
              }}
              uploading={uploading}
              progress={uploadProgress}
              loadedBytes={loadedBytes}
              totalBytes={totalBytes}
              disabled={guest}
            />
            <p className="mt-2 text-[13px] text-muted font-medium">
              Big scan? Compressing the PDF first makes it upload and process faster, but heavy
              compression can blur small text and hurt question extraction. Compress only if the
              upload is slow or fails.
            </p>
          </div>

          <div>
            <label htmlFor="exam-type" className="block text-[13px] font-semibold text-fg mb-1.5">
              Which exam is this paper for? <span className="font-normal text-muted">(optional)</span>
            </label>
            <select
              id="exam-type"
              value={examType}
              onChange={(event) => setExamType(event.target.value)}
              disabled={uploading}
              className="w-full px-3 py-2.5 rounded-lg border border-fg/20 bg-card text-fg focus:outline-none focus:ring-2 focus:ring-accent"
            >
              <option value="">Select an exam (optional)</option>
              {EXAM_GROUPS.map((group) => (
                <optgroup key={group.label} label={group.label}>
                  {group.exams.map((exam) => <option key={exam} value={exam}>{exam}</option>)}
                </optgroup>
              ))}
              <option value="Other">Other exam (enter name)</option>
            </select>
            {examType === 'Other' && (
              <div className="mt-4">
                <label htmlFor="custom-exam" className="block text-[13px] font-semibold text-fg mb-1.5">Exam name</label>
                <input
                  id="custom-exam"
                  value={customExam}
                  onChange={(event) => setCustomExam(event.target.value)}
                  required
                  minLength={2}
                  maxLength={120}
                  disabled={uploading}
                  placeholder="Enter the exam name printed on the paper"
                  className="w-full px-3 py-2.5 rounded-lg border border-fg/20 bg-card text-fg focus:outline-none focus:ring-2 focus:ring-accent"
                />
              </div>
            )}
            <p className="mt-1.5 text-[12px] text-muted">You can leave this blank. If you select an exam, we check it against the paper when possible.</p>
          </div>

          {formError && (
            <p role="alert" className="text-sm font-semibold text-red-500 bg-red-500/10 border border-red-500/30 rounded-xl px-4 py-3">
              {formError}
            </p>
          )}
          <button
            type="submit"
            disabled={uploading || (guest ? false : (!file || (examType === 'Other' && customExam.trim().length < 2)))}
            className="!mt-4 w-full py-3 bg-accent hover:bg-accenth text-onaccent font-bold rounded-lg transition-colors disabled:bg-accent/15 disabled:text-muted disabled:cursor-not-allowed"
          >
            {uploading ? (
              <span className="inline-flex items-center gap-2 justify-center">
                <svg className="w-4 h-4 animate-spin text-fg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                Uploading ({uploadProgress}%)…
              </span>
            ) : guest ? (
              'Sign in to upload'
            ) : (
              'Upload & Process'
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
