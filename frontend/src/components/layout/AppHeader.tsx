import { Link, useLocation, useNavigate } from "react-router-dom";
import { LogOut, Radio, Trophy, User as UserIcon } from "lucide-react";
import { useAuthStore } from "../../stores/auth-store";

export function AppHeader() {
  const { user, clearSession } = useAuthStore();
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = () => {
    clearSession();
    navigate("/");
  };

  return (
    <header className="sticky top-0 z-30 border-b border-border bg-bg/95 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center justify-between px-4">
        <div className="flex items-center gap-6">
          <Link to="/" className="flex items-center gap-2 font-bold tracking-tight">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-accent text-bg">
              <Radio className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="text-base text-text-primary">
              Krikbuzz <span className="text-accent">Live</span>
            </span>
          </Link>

          <nav aria-label="Primary" className="hidden items-center gap-4 text-sm sm:flex">
            <Link
              to="/"
              className={`transition-colors ${
                location.pathname === "/"
                  ? "font-semibold text-accent"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              Matches
            </Link>
            <Link
              to="/matches/demo"
              className={`transition-colors ${
                location.pathname.startsWith("/matches/")
                  ? "font-semibold text-accent"
                  : "text-text-secondary hover:text-text-primary"
              }`}
            >
              Live Centre
            </Link>
            <Link
              to="/matches/demo?tab=predictions"
              className="flex items-center gap-1 text-text-secondary transition-colors hover:text-text-primary"
            >
              <Trophy className="h-3.5 w-3.5" aria-hidden="true" />
              Leaderboard
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-3 text-sm">
          {user ? (
            <>
              <div className="hidden items-center gap-2 rounded-lg border border-border bg-surface px-2.5 py-1 text-xs text-text-secondary sm:flex">
                <UserIcon className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span className="max-w-[120px] truncate text-text-primary">{user.name}</span>
                {user.role === "admin" && (
                  <span className="rounded bg-accent/20 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-accent">
                    Admin
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-text-secondary transition-colors hover:border-danger/50 hover:text-danger"
                aria-label="Log out"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Logout</span>
              </button>
            </>
          ) : (
            <div className="flex items-center gap-2">
              <Link
                to="/login"
                className="rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-text-primary transition-colors hover:bg-surface-raised"
              >
                Login
              </Link>
              <Link
                to="/signup"
                className="rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-bg transition-colors hover:bg-accent-strong"
              >
                Sign Up
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
