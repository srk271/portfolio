import clsx from "clsx";
import { Download, Loader2, Menu } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { downloadFile } from "@/api/client";
import { useActiveJobsCount } from "@/api/hooks/useResearch";
import { errorMessage } from "@/lib/errors";
import { buttonClasses } from "@/components/ui/Button";

function ActiveJobsIndicator() {
  const { data } = useActiveJobsCount();
  const count = data?.total ?? 0;
  if (count === 0) return null;
  return (
    <Link
      to="/research"
      className="inline-flex h-8 items-center gap-1.5 rounded-full bg-sky-50 px-3 text-xs font-medium text-sky-800 ring-1 ring-sky-200 ring-inset hover:bg-sky-100 dark:bg-sky-400/10 dark:text-sky-300 dark:ring-sky-400/30"
      aria-label={`${count} research ${count === 1 ? "job" : "jobs"} running or queued. Open Research Workspace.`}
      title="Research jobs running or queued"
    >
      <Loader2 className="size-3.5 animate-spin" aria-hidden="true" />
      <span className="tabular-nums">{count}</span>
      <span>active</span>
    </Link>
  );
}

function ExportButton() {
  const [state, setState] = useState<{ status: "idle" | "loading" | "error" | "done"; message?: string }>({ status: "idle" });

  useEffect(() => {
    if (state.status !== "error" && state.status !== "done") return;
    const handle = window.setTimeout(() => setState({ status: "idle" }), state.status === "error" ? 8000 : 3000);
    return () => window.clearTimeout(handle);
  }, [state.status]);

  const onExport = async () => {
    setState({ status: "loading" });
    try {
      const name = await downloadFile("/export/xlsx", "internship-portal.xlsx");
      setState({ status: "done", message: `Downloaded ${name}` });
    } catch (error) {
      setState({ status: "error", message: errorMessage(error) });
    }
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => void onExport()}
        disabled={state.status === "loading"}
        className={buttonClasses("primary", "md", "px-2.5 sm:px-3.5")}
        aria-label="Export to Excel"
      >
        {state.status === "loading" ? (
          <Loader2 className="size-4 animate-spin" aria-hidden="true" />
        ) : (
          <Download className="size-4" aria-hidden="true" />
        )}
        <span className="hidden sm:inline">Export to Excel</span>
      </button>
      <div aria-live="polite" className="absolute top-full right-0 z-40 mt-2 w-72 max-w-[calc(100vw-2rem)]">
        {(state.status === "error" || state.status === "done") && (
          <div
            role={state.status === "error" ? "alert" : "status"}
            className={clsx(
              "rounded-lg px-3 py-2 text-xs shadow-lg ring-1",
              state.status === "error"
                ? "bg-red-50 text-red-800 ring-red-200 dark:bg-red-950 dark:text-red-200 dark:ring-red-500/30"
                : "bg-emerald-50 text-emerald-800 ring-emerald-200 dark:bg-emerald-950 dark:text-emerald-200 dark:ring-emerald-500/30",
            )}
          >
            <p className="font-semibold">{state.status === "error" ? "Export failed" : "Export ready"}</p>
            <p className="mt-0.5">{state.message}</p>
          </div>
        )}
      </div>
    </div>
  );
}

export function TopBar({ title, description, onOpenNav }: { title: string; description: string; onOpenNav: () => void }) {
  return (
    <header className="sticky top-0 z-20 border-b border-zinc-200 bg-white/85 backdrop-blur supports-[backdrop-filter]:bg-white/70 dark:border-zinc-800 dark:bg-zinc-950/80">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6 lg:px-8">
        <button
          type="button"
          onClick={onOpenNav}
          aria-label="Open navigation"
          className="-ml-1 rounded-lg p-2 text-zinc-600 hover:bg-zinc-100 lg:hidden dark:text-zinc-300 dark:hover:bg-zinc-800"
        >
          <Menu className="size-5" aria-hidden="true" />
        </button>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-base font-semibold text-zinc-900 sm:text-lg dark:text-zinc-50">{title}</h1>
          {description && <p className="hidden truncate text-xs text-zinc-500 md:block dark:text-zinc-400">{description}</p>}
        </div>
        <ActiveJobsIndicator />
        <ExportButton />
      </div>
    </header>
  );
}
