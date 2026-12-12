import { Link } from 'react-router-dom';

/**
 * Shown on pages a visitor can browse without an account.
 * The page shell and sample/empty states stay visible; only account actions need sign-in.
 */
export default function GuestNotice({ what }: { what: string }) {
  return (
    <div className="mb-5 rounded-2xl border border-accent/40 bg-accent/10 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
      <p className="text-sm font-semibold text-fg">
        Browsing as a guest. Sign in to {what}.
      </p>
      <div className="flex items-center gap-2">
        <Link
          to="/login"
          className="px-4 py-2 rounded-xl bg-accent text-onaccent text-sm font-black hover:bg-accenth transition-colors"
        >
          Sign in
        </Link>
        <Link
          to="/register"
          className="px-4 py-2 rounded-xl border border-fg/25 text-fg text-sm font-bold hover:bg-fg/5 transition-colors"
        >
          Create account
        </Link>
      </div>
    </div>
  );
}
