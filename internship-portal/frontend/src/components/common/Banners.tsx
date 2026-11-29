import clsx from "clsx";
import { CircleAlert, Info, KeyRound, RefreshCw, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { isApiError } from "@/api/client";
import { errorMessage } from "@/lib/errors";
import { Button } from "@/components/ui/Button";

type BannerTone = "error" | "warning" | "info";

const toneStyles: Record<BannerTone, { box: string; icon: ReactNode }> = {
  error: {
    box: "border-red-200 bg-red-50 text-red-800 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200",
    icon: <CircleAlert className="size-5 shrink-0 text-red-500 dark:text-red-400" aria-hidden="true" />,
  },
  warning: {
    box: "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-100",
    icon: <TriangleAlert className="size-5 shrink-0 text-amber-500 dark:text-amber-400" aria-hidden="true" />,
  },
  info: {
    box: "border-sky-200 bg-sky-50 text-sky-900 dark:border-sky-500/30 dark:bg-sky-500/10 dark:text-sky-100",
    icon: <Info className="size-5 shrink-0 text-sky-500 dark:text-sky-400" aria-hidden="true" />,
  },
};

export interface BannerProps {
  tone?: BannerTone;
  title: ReactNode;
  children?: ReactNode;
  actions?: ReactNode;
  icon?: ReactNode;
  className?: string;
}

export function Banner({ tone = "info", title, children, actions, icon, className }: BannerProps) {
  const style = toneStyles[tone];
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={clsx("flex flex-col gap-3 rounded-xl border px-4 py-3 sm:flex-row sm:items-start", style.box, className)}
    >
      <div className="flex min-w-0 flex-1 gap-3">
        {icon ?? style.icon}
        <div className="min-w-0 text-sm">
          <p className="font-semibold">{title}</p>
          {children && <div className="mt-1 space-y-1 opacity-90">{children}</div>}
        </div>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2 pl-8 sm:pl-0">{actions}</div>}
    </div>
  );
}

function errorTitle(error: unknown): string {
  if (isApiError(error)) {
    if (error.code === "network_error" || error.status >= 500) return "Couldn't load data from the API";
    if (error.code === "not_found") return "Not found";
    if (error.code === "daily_limit_reached") return "Daily research limit reached";
    if (error.code === "validation_error") return "Please check your input";
    if (error.code === "conflict") return "This clashes with an existing record";
    return "Something went wrong";
  }
  return "Something went wrong";
}

export interface ErrorBannerProps {
  error: unknown;
  onRetry?: () => void;
  retrying?: boolean;
  title?: string;
  className?: string;
}

export function ErrorBanner({ error, onRetry, retrying, title, className }: ErrorBannerProps) {
  if (isApiError(error) && error.code === "anthropic_not_configured") {
    return <NotConfiguredBanner message={error.message} className={className} />;
  }
  const details = isApiError(error) && error.code === "daily_limit_reached" ? error.details : null;
  // Retrying a missing record can never succeed, so a 404 gets no Retry button.
  const canRetry = onRetry && !(isApiError(error) && error.status === 404);
  const resetsAt = details && typeof details.resets_at === "string" ? details.resets_at : null;
  return (
    <Banner
      tone="error"
      title={title ?? errorTitle(error)}
      className={className}
      actions={
        canRetry && (
          <Button size="sm" onClick={onRetry} loading={retrying} icon={<RefreshCw className="size-3.5" aria-hidden="true" />}>
            Retry
          </Button>
        )
      }
    >
      <p>{errorMessage(error)}</p>
      {resetsAt && <p>Limits reset at {new Date(resetsAt).toLocaleString()}.</p>}
      {isApiError(error) && error.status > 0 && (
        <p className="font-mono text-xs opacity-70">
          {error.code} · HTTP {error.status}
        </p>
      )}
    </Banner>
  );
}

/** Shown when ANTHROPIC_API_KEY is missing (settings.anthropic.configured=false or a 503). */
export function NotConfiguredBanner({
  message,
  hint,
  className,
}: {
  message?: string | null;
  hint?: string | null;
  className?: string;
}) {
  return (
    <Banner
      tone="warning"
      icon={<KeyRound className="size-5 shrink-0 text-amber-500 dark:text-amber-400" aria-hidden="true" />}
      title="Research is disabled: ANTHROPIC_API_KEY is not configured"
      className={className}
      actions={
        <Link
          to="/settings"
          className="inline-flex h-8 items-center rounded-lg bg-white px-3 text-sm font-medium text-amber-900 shadow-xs ring-1 ring-amber-300 ring-inset hover:bg-amber-100 dark:bg-transparent dark:text-amber-100 dark:ring-amber-500/40 dark:hover:bg-amber-500/10"
        >
          Open Settings
        </Link>
      }
    >
      {message && <p>{message}</p>}
      <ol className="list-decimal space-y-0.5 pl-5">
        <li>
          Create <code className="rounded bg-amber-100 px-1 font-mono text-xs dark:bg-amber-500/20">internship-portal/.env</code>{" "}
          (copy <code className="rounded bg-amber-100 px-1 font-mono text-xs dark:bg-amber-500/20">.env.example</code>).
        </li>
        <li>
          Add the line{" "}
          <code className="rounded bg-amber-100 px-1 font-mono text-xs dark:bg-amber-500/20">ANTHROPIC_API_KEY=sk-ant-…</code>{" "}
          (get a key at console.anthropic.com).
        </li>
        <li>Restart the backend server. Browsing, editing and export keep working meanwhile.</li>
      </ol>
      {hint && hint !== message && <p className="text-xs opacity-80">{hint}</p>}
    </Banner>
  );
}
