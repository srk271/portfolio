import { Loader2 } from "lucide-react";
import { useEffect, type ReactNode } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";
import { setUnauthorizedHandler } from "@/api/client";
import { useAuthStatus } from "@/api/hooks/useAuth";

/**
 * Calls /api/auth/status on load. With auth enabled and no session → /login?next=…
 * If the status call itself fails (backend down) the app still renders so pages can show
 * their own error states.
 */
export function AuthGate({ children }: { children: ReactNode }) {
  const navigate = useNavigate();
  const location = useLocation();
  const auth = useAuthStatus();

  useEffect(() => {
    setUnauthorizedHandler((path) => {
      if (window.location.pathname.startsWith("/login")) return;
      navigate(`/login?next=${encodeURIComponent(path)}`, { replace: true });
    });
    return () => setUnauthorizedHandler(null);
  }, [navigate]);

  if (auth.isPending) {
    return (
      <div className="flex min-h-dvh items-center justify-center text-sm text-zinc-500" role="status">
        <Loader2 className="mr-2 size-4 animate-spin" aria-hidden="true" />
        Loading…
      </div>
    );
  }

  if (auth.data && auth.data.auth_enabled && !auth.data.authenticated) {
    const next = location.pathname + location.search;
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />;
  }

  return <>{children}</>;
}
