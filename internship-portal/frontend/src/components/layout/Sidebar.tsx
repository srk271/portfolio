import clsx from "clsx";
import { LogOut, Radar, X } from "lucide-react";
import { NavLink } from "react-router";
import { useAuthStatus, useLogout } from "@/api/hooks/useAuth";
import { useSettings } from "@/api/hooks/useSettings";
import { NAV_ITEMS } from "./nav";

function Brand() {
  return (
    <div className="flex items-center gap-2.5">
      <span className="flex size-8 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm dark:bg-indigo-500">
        <Radar className="size-4.5" aria-hidden="true" />
      </span>
      <span className="leading-tight">
        <span className="block text-sm font-semibold text-zinc-900 dark:text-zinc-50">Internship Research</span>
        <span className="block text-xs text-zinc-500 dark:text-zinc-400">Portal</span>
      </span>
    </div>
  );
}

function ApiStatus() {
  const settings = useSettings();
  let dot = "bg-zinc-400";
  let text = "Checking API…";
  if (settings.isError) {
    dot = "bg-red-500";
    text = "API unreachable";
  } else if (settings.data) {
    dot = settings.data.anthropic.configured ? "bg-emerald-500" : "bg-amber-500";
    text = settings.data.anthropic.configured ? "Research ready" : "API key not configured";
  }
  return (
    <div className="flex items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
      <span className={clsx("size-2 rounded-full", dot)} aria-hidden="true" />
      <span>{text}</span>
      {settings.data && <span className="ml-auto tabular-nums">v{settings.data.version}</span>}
    </div>
  );
}

/** Only rendered when PORTAL_PASSWORD is set (auth enabled). */
function SignOutButton() {
  const auth = useAuthStatus();
  const logout = useLogout();
  if (!auth.data?.auth_enabled) return null;
  return (
    <button
      type="button"
      onClick={() => logout.mutate()}
      disabled={logout.isPending}
      className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-zinc-900 disabled:opacity-50 dark:text-zinc-400 dark:hover:text-zinc-100"
    >
      <LogOut className="size-3.5" aria-hidden="true" />
      Sign out
    </button>
  );
}

export function SidebarContent({ onNavigate, onClose }: { onNavigate?: () => void; onClose?: () => void }) {
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between px-5">
        <Brand />
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation"
            className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-zinc-100"
          >
            <X className="size-5" aria-hidden="true" />
          </button>
        )}
      </div>
      <nav aria-label="Main" className="flex-1 overflow-y-auto px-3 py-2">
        <ul className="space-y-0.5">
          {NAV_ITEMS.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.end}
                onClick={onNavigate}
                className={({ isActive }) =>
                  clsx(
                    "group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300"
                      : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800/70 dark:hover:text-zinc-100",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <item.icon
                      className={clsx(
                        "size-4.5 shrink-0",
                        isActive ? "text-indigo-600 dark:text-indigo-400" : "text-zinc-400 group-hover:text-zinc-600 dark:group-hover:text-zinc-300",
                      )}
                      aria-hidden="true"
                    />
                    {item.label}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="border-t border-zinc-200 px-5 py-4 dark:border-zinc-800">
        <ApiStatus />
        <SignOutButton />
      </div>
    </div>
  );
}

/** Fixed sidebar on large screens; the mobile drawer reuses SidebarContent. */
export function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-zinc-200 bg-white lg:block dark:border-zinc-800 dark:bg-zinc-900">
      <SidebarContent />
    </aside>
  );
}
