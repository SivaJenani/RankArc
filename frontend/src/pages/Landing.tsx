import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';

const slides = [
  {
    kicker: 'MOCK TESTS',
    lines: ['PRACTICE REAL PAPERS.', 'TIMED. HONEST.', 'SCORED INSTANTLY.'],
    blurb:
      'Upload your question paper PDF. RankArc turns it into a timed mock test and scores your attempt the moment you finish.',
    stat: 'SAMPLE · 180 QUESTIONS · 03:00:00',
  },
  {
    kicker: '1V1 BATTLES',
    lines: ['CHALLENGE FRIENDS.', 'SAME PAPER.', 'HIGHER SCORE WINS.'],
    blurb:
      'Share a room code, write the same timed paper together and let the scoreboard settle it.',
    stat: 'SAMPLE · +1 CORRECT · 0 WRONG',
  },
  {
    kicker: 'ATTEMPT HISTORY',
    lines: ['REVIEW PAST', 'ATTEMPTS.', 'SEE YOUR ARC.'],
    blurb:
      'Check scores, accuracy and answer breakdowns from your recent attempts, so you can see the arc in RankArc.',
    stat: 'SAMPLE · ACCURACY BY ATTEMPT',
  },
];

const features = [
  {
    n: '01',
    title: 'Upload your paper',
    text: 'Upload a question paper PDF and get a structured question set you can review.',
    to: '/upload',
  },
  {
    n: '02',
    title: 'Review and edit',
    text: 'Fix question text, choices and the answer key before the test starts.',
    to: '/dashboard',
  },
  {
    n: '03',
    title: 'Take timed tests',
    text: 'A timed test screen with a question palette and instant scoring at submit.',
    to: '/dashboard',
  },
  {
    n: '04',
    title: 'Battle 1v1',
    text: 'Share a room code. Same paper, same clock, higher score wins.',
    to: '/battle',
  },
];

function OutlineLine({ children }: { children: string }) {
  return (
    <span
      className="block text-transparent"
      style={{ WebkitTextStroke: '2px #5DD62C' }}
    >
      {children}
    </span>
  );
}

function TestScreenMock() {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute bottom-36 right-10 hidden w-[360px] xl:block 2xl:w-[400px]"
    >
      <div className="relative rotate-2">
        <div className="rounded-2xl border border-[#5DD62C]/40 bg-[#111609]/90 p-5 shadow-2xl backdrop-blur-sm">
          <div className="flex items-center justify-between gap-3">
            <p className="text-[10px] font-bold tracking-[0.18em] text-[#5DD62C]">
              SAMPLE · QUESTION 42/180
            </p>
            <span className="rounded-full border border-[#5DD62C]/40 px-3 py-1 text-[11px] font-bold tracking-widest text-[#5DD62C]">
              02:59:41
            </span>
          </div>
          <div className="mt-4 space-y-2">
            <div className="h-2 rounded bg-white/15" />
            <div className="h-2 w-4/5 rounded bg-white/15" />
          </div>
          <div className="mt-4 space-y-2">
            {['A', 'B', 'C', 'D'].map((opt, i) => (
              <div
                key={opt}
                className={`flex items-center gap-3 rounded-lg border px-3 py-2 text-xs font-bold ${
                  i === 2
                    ? 'border-[#5DD62C] bg-[#5DD62C]/15 text-[#5DD62C]'
                    : 'border-white/10 text-white/50'
                }`}
              >
                <span>{opt}</span>
                <div
                  className={`h-1.5 flex-1 rounded ${
                    i === 2 ? 'bg-[#5DD62C]/70' : 'bg-white/10'
                  }`}
                />
              </div>
            ))}
          </div>
          <div className="mt-4 grid grid-cols-9 gap-1.5">
            {Array.from({ length: 36 }).map((_, i) => (
              <div
                key={i}
                className={`aspect-square rounded ${
                  i < 28
                    ? 'bg-[#5DD62C]/80'
                    : i === 28
                      ? 'border-2 border-[#5DD62C]'
                      : 'bg-white/10'
                }`}
              />
            ))}
          </div>
        </div>
        <div className="absolute -left-7 -top-5 -rotate-6 rounded-xl border border-white/15 bg-[#111609]/90 px-3 py-2 text-xs font-bold text-white/80">
          +1 CORRECT
        </div>
        <div className="absolute -bottom-5 -right-4 rotate-3 rounded-xl bg-[#5DD62C] px-4 py-2.5 font-black text-[#0F0F0F]">
          TOP SCORE
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  const { token } = useAuthStore();
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const id = window.setInterval(() => {
      setIndex((i) => (i + 1) % slides.length);
    }, 5000);
    return () => window.clearInterval(id);
  }, []);

  const slide = slides[index];

  return (
    <main className="bg-page text-fg">
      {/* HERO */}
      <section className="relative overflow-hidden bg-[#0B0F09] text-[#F8F8F8]">
        <div aria-hidden className="absolute inset-0">
          <div className="absolute -top-40 right-[-10%] h-[520px] w-[520px] rounded-full bg-[#5DD62C]/15 blur-[120px]" />
          <div className="absolute bottom-[-30%] left-[-10%] h-[420px] w-[420px] rounded-full bg-[#337418]/25 blur-[100px]" />
          <div
            className="absolute inset-0 opacity-[0.06]"
            style={{
              backgroundImage:
                'linear-gradient(#5DD62C 1px, transparent 1px), linear-gradient(90deg, #5DD62C 1px, transparent 1px)',
              backgroundSize: '56px 56px',
            }}
          />
        </div>

        <TestScreenMock />

        <div className="relative mx-auto flex min-h-[88vh] max-w-7xl flex-col justify-center px-6 pb-24 pt-14 lg:px-10">
          <p className="text-[11px] font-extrabold tracking-[0.28em] text-[#5DD62C]">
            {slide.kicker} · RANKARC
          </p>

          <h1 className="mt-6 max-w-3xl text-5xl font-black leading-[0.95] tracking-tight sm:text-6xl xl:max-w-[62%] 2xl:text-7xl">
            <span className="block">{slide.lines[0]}</span>
            <OutlineLine>{slide.lines[1]}</OutlineLine>
            <span className="block">{slide.lines[2]}</span>
          </h1>

          <div className="mt-10 flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between xl:pr-[460px]">
            <div className="flex flex-wrap gap-3">
              <Link to="/dashboard">
                <button className="rounded-md bg-[#5DD62C] px-7 py-4 text-sm font-extrabold tracking-wide text-[#0F0F0F] transition-colors hover:bg-[#6FEB3E]">
                  START A MOCK TEST →
                </button>
              </Link>
              {token ? (
                <Link to="/upload">
                  <button className="rounded-md border-2 border-white/60 px-7 py-4 text-sm font-extrabold tracking-wide text-white transition-colors hover:bg-white hover:text-[#0F0F0F]">
                    UPLOAD A PAPER
                  </button>
                </Link>
              ) : (
                <Link to="/login">
                  <button className="rounded-md border-2 border-white/60 px-7 py-4 text-sm font-extrabold tracking-wide text-white transition-colors hover:bg-white hover:text-[#0F0F0F]">
                    SIGN IN
                  </button>
                </Link>
              )}
            </div>
            <p className="max-w-sm border-l-4 border-[#5DD62C] pl-4 text-sm leading-relaxed text-white/70">
              {slide.blurb}
            </p>
          </div>

          {/* slide indicator */}
          <div className="absolute bottom-8 left-6 right-6 flex items-center justify-between lg:left-10 lg:right-10">
            <div className="flex items-center gap-4 text-xs font-bold tracking-widest text-white/70">
              <span className="text-white">0{index + 1}</span>
              <div className="h-[3px] w-40 overflow-hidden rounded bg-white/20">
                <div
                  className="h-full bg-[#5DD62C] transition-all duration-700"
                  style={{ width: `${((index + 1) / slides.length) * 100}%` }}
                />
              </div>
              <span>0{slides.length}</span>
            </div>
            <span className="hidden text-[11px] font-bold tracking-[0.2em] text-[#5DD62C] sm:block">
              {slide.stat}
            </span>
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section id="features" className="mx-auto max-w-7xl px-6 py-20 lg:px-10 lg:py-28">
        <h2 className="text-4xl font-black leading-[0.95] tracking-tight sm:text-6xl">
          <span className="block">EVERYTHING YOU NEED</span>
          <OutlineLine>TO OUTRANK THE PAPER</OutlineLine>
        </h2>

        <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {features.map((f) => (
            <Link
              key={f.n}
              to={f.to}
              className="group rounded-2xl border border-fg/10 bg-card p-6 transition-colors hover:border-[#5DD62C]"
            >
              <p className="text-xs font-extrabold tracking-[0.2em] text-[#337418] dark:text-[#5DD62C]">
                {f.n}
              </p>
              <h3 className="mt-4 text-xl font-extrabold text-fg group-hover:text-[#337418] dark:group-hover:text-[#5DD62C]">
                {f.title}
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-muted">{f.text}</p>
              <span className="mt-5 inline-block text-sm font-bold text-[#337418] dark:text-[#5DD62C]">
                Open →
              </span>
            </Link>
          ))}
        </div>
      </section>
    </main>
  );
}
