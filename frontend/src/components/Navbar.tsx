import { useEffect, useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import ThemeToggle from './ThemeToggle';
import { useAuthStore } from '../store/authStore';

type IconProps = { className?: string };

const stroke = {
  fill: 'none' as const,
  stroke: 'currentColor',
  strokeWidth: 2,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
  viewBox: '0 0 24 24',
};

const SwordsIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <path d="M14.5 17.5 3 6V3h3l11.5 11.5" />
    <path d="M13 19l6-6" />
    <path d="M16 16l4 4" />
    <path d="M19 21l2 2" />
    <path d="M14.5 6.5 18 3h3v3l-3.5 3.5" />
    <path d="M5 14l4 4" />
    <path d="M7 17l-3 3" />
    <path d="M3 19l2 2" />
  </svg>
);

const DashboardIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <rect x="3" y="3" width="7" height="9" rx="1.5" />
    <rect x="14" y="3" width="7" height="5" rx="1.5" />
    <rect x="14" y="12" width="7" height="9" rx="1.5" />
    <rect x="3" y="16" width="7" height="5" rx="1.5" />
  </svg>
);

const ClipboardIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <rect x="5" y="4" width="14" height="17" rx="2" />
    <path d="M9 4V3h6v1" />
    <path d="M9 11h6" />
    <path d="M9 15h4" />
  </svg>
);

const HistoryIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <path d="M3 12a9 9 0 1 0 3-6.7" />
    <path d="M3 4v5h5" />
    <path d="M12 7v5l3.5 2" />
  </svg>
);

const LoginIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4" />
    <path d="M10 17l5-5-5-5" />
    <path d="M15 12H3" />
  </svg>
);

const RegisterIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <circle cx="9" cy="8" r="3.5" />
    <path d="M3.5 20c.6-3.5 2.8-5.5 5.5-5.5s4.9 2 5.5 5.5" />
    <path d="M18 8v6" />
    <path d="M15 11h6" />
  </svg>
);

const LogoutIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
    <path d="M16 17l5-5-5-5" />
    <path d="M21 12H9" />
  </svg>
);

const MenuIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <path d="M4 7h16" />
    <path d="M4 12h16" />
    <path d="M4 17h16" />
  </svg>
);

const CloseIcon = ({ className }: IconProps) => (
  <svg className={className} {...stroke}>
    <path d="M6 6l12 12" />
    <path d="M18 6L6 18" />
  </svg>
);

export default function Navbar() {
  const { user, token, logout } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMenuOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const handleLogout = () => {
    setMenuOpen(false);
    logout();
    navigate('/login');
  };

  const drawerLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-semibold transition-colors ${
      isActive
        ? 'text-accent bg-accent/10'
        : 'text-invfg hover:text-accent hover:bg-invfg/5'
    }`;

  const initial = (user?.email?.[0] ?? 'U').toUpperCase();

  const showMobileNavigation = !!token && !location.pathname.startsWith('/test/');
  return (
    <>
      {/* Slim top bar: menu icon + logo on the left, theme toggle on the right */}
      <nav className="sticky top-0 z-50 bg-nav/95 backdrop-blur border-b border-deeptext shadow-md">
        <div className="page-frame">
          <div className="flex items-center justify-between gap-3 min-h-16 py-2.5">
            <div className="flex items-center gap-3">
              <button
                type="button"
                aria-label={menuOpen ? 'Close menu' : 'Open menu'}
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((open) => !open)}
                className="nav-menu-button !p-0 w-11 h-11 !rounded-lg !bg-transparent border border-invfg/30 text-invfg hover:!bg-invfg/10 hover:text-accent flex items-center justify-center transition-colors"
              >
                {menuOpen ? <CloseIcon className="w-5 h-5" /> : <MenuIcon className="w-5 h-5" />}
              </button>
              <Link to="/" className="flex items-center gap-2 group shrink-0">
                <div className="w-8 h-8 bg-accent rounded-lg rounded-bl-sm flex items-center justify-center font-black text-onaccent text-lg group-hover:scale-105 transition-transform">
                  R
                </div>
                <span className="text-invfg font-extrabold text-lg tracking-tight">RankArc</span>
              </Link>
            </div>

            <div className="flex items-center gap-2">
              {!token && (
                <div className="hidden sm:flex items-center gap-2">
                  <NavLink
                    to="/login"
                    className="flex items-center gap-2 text-invfg hover:text-accent text-sm font-medium px-3 py-2 rounded-lg hover:bg-invfg/5 transition-colors"
                  >
                    <LoginIcon className="w-4 h-4" />
                    Login
                  </NavLink>
                  <Link
                    to="/register"
                    className="flex items-center gap-2 text-sm bg-accent hover:bg-accenth text-onaccent px-4 py-2 rounded-lg font-bold transition-colors"
                  >
                    <RegisterIcon className="w-4 h-4" />
                    Register
                  </Link>
                </div>
              )}
              <ThemeToggle />
            </div>
          </div>
        </div>
      </nav>

      {showMobileNavigation && (
        <>
          <nav aria-label="Main navigation" className="mobile-navigation sm:hidden">
            {[
              { to: '/dashboard', label: 'Home', Icon: DashboardIcon },
              { to: '/mock-tests', label: 'Tests', Icon: ClipboardIcon },
              { to: '/history', label: 'History', Icon: HistoryIcon },
              { to: '/battle', label: 'Battle', Icon: SwordsIcon },
            ].map(({ to, label, Icon }) => (
              <NavLink key={to} to={to} className={({ isActive }) =>
                `flex flex-col items-center justify-center gap-1 rounded-lg py-2 text-xs font-semibold ${isActive ? 'bg-accent/15 text-deeptext' : 'text-muted'}`
              }>
                <Icon className="w-5 h-5" />
                {label}
              </NavLink>
            ))}
          </nav>
        </>
      )}

      {/* Backdrop */}
      {menuOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60"
          aria-hidden="true"
          onClick={() => setMenuOpen(false)}
        />
      )}

      {/* Left side menu */}
      <aside
        className={`fixed top-0 left-0 z-50 h-full w-72 max-w-[85vw] bg-nav border-r border-invfg/10 shadow-2xl flex flex-col transition-transform duration-200 ease-out ${
          menuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
        aria-hidden={!menuOpen}
        {...(!menuOpen ? { inert: '' } : {})}
      >
        <div className="flex items-center justify-between gap-3 px-4 min-h-16 py-2.5 border-b border-invfg/10">
          <Link to="/" className="flex items-center gap-2 group">
            <div className="w-8 h-8 bg-accent rounded-lg rounded-bl-sm flex items-center justify-center font-black text-onaccent text-lg group-hover:scale-105 transition-transform">
              R
            </div>
            <span className="text-invfg font-extrabold text-lg tracking-tight">RankArc</span>
          </Link>
          <button
            type="button"
            aria-label="Close menu"
            onClick={() => setMenuOpen(false)}
            className="!p-0 w-11 h-11 !rounded-lg !bg-transparent border border-invfg/30 text-invfg hover:!bg-invfg/10 flex items-center justify-center"
          >
            <CloseIcon className="w-5 h-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-4 flex flex-col gap-1.5">
          {token ? (
            <>
              {user && (
                <div className="flex items-center gap-3 px-4 py-2.5 mb-2 rounded-xl bg-invfg/5">
                  <div className="w-11 h-11 rounded-full bg-accent/15 border border-accent/40 text-accent flex items-center justify-center text-sm font-extrabold">
                    {initial}
                  </div>
                  <span className="text-invfg/70 text-sm font-medium truncate">{user.email}</span>
                </div>
              )}
              <NavLink className={drawerLinkClass} to="/dashboard">
                <DashboardIcon className="w-5 h-5" />
                Dashboard
              </NavLink>
              <NavLink className={drawerLinkClass} to="/mock-tests">
                <ClipboardIcon className="w-5 h-5" />
                Mock Tests
              </NavLink>
              <NavLink className={drawerLinkClass} to="/history">
                <HistoryIcon className="w-5 h-5" />
                History
              </NavLink>
              <NavLink className={drawerLinkClass} to="/battle">
                <SwordsIcon className="w-5 h-5" />
                Battle
              </NavLink>
              <NavLink className={drawerLinkClass} to="/profile">
                <RegisterIcon className="w-5 h-5" />
                Profile settings
              </NavLink>
            </>
          ) : (
            <>
              {/* Guests can open these pages, so they belong in the drawer too. */}
              <NavLink className={drawerLinkClass} to="/dashboard">
                <DashboardIcon className="w-5 h-5" />
                Dashboard
              </NavLink>
              <NavLink className={drawerLinkClass} to="/history">
                <HistoryIcon className="w-5 h-5" />
                History
              </NavLink>
              <NavLink className={drawerLinkClass} to="/battle">
                <SwordsIcon className="w-5 h-5" />
                Battle
              </NavLink>
              <NavLink className={drawerLinkClass} to="/login">
                <LoginIcon className="w-5 h-5" />
                Login
              </NavLink>
              <NavLink className={drawerLinkClass} to="/register">
                <RegisterIcon className="w-5 h-5" />
                Register
              </NavLink>
            </>
          )}
        </div>

        {token && (
          <div className="px-3 py-4 border-t border-invfg/10">
            <button
              onClick={handleLogout}
              className="w-full flex items-center justify-center gap-2 text-sm bg-accent hover:bg-accenth text-onaccent px-4 py-3 rounded-xl font-bold transition-colors"
            >
              <LogoutIcon className="w-4 h-4" />
              Logout
            </button>
          </div>
        )}
      </aside>
    </>
  );
}
