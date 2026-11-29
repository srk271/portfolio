import { Ban, ChevronRight, CircleAlert, RotateCcw, X } from "lucide-react";
import { Link } from "react-router";
import { useCancelJob, useJob, useRetryJob } from "@/api/hooks/useResearch";
import { INPUT_TYPE_LABELS, JOB_ORIGIN_LABELS, JOB_STEP_LABELS } from "@/api/labels";
import type { ResearchJobDetail, ResearchJobSummary } from "@/api/types";
import { isActiveJob } from "@/lib/constants";
import { formatCost, pluralize } from "@/lib/format";
import { ErrorBanner } from "@/components/common/Banners";
import { errorMessage } from "@/lib/errors";
import { Collapsible, RelativeTime } from "@/components/common/Display";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button, IconButton } from "@/components/ui/Button";
import { ProgressBar, type ProgressBarProps } from "@/components/ui/ProgressBar";
import { SkeletonText } from "@/components/ui/Skeleton";
import { JobResultChips } from "./JobResults";

function progressTone(job: ResearchJobSummary): ProgressBarProps["tone"] {
  switch (job.status) {
    case "succeeded":
      return "green";
    case "partial":
      return "amber";
    case "failed":
      return "red";
    case "cancelled":
      return "gray";
    default:
      return "indigo";
  }
}

export interface JobCardProps {
  jobId: number;
  initial?: ResearchJobSummary;
  onRetried?: (job: ResearchJobSummary) => void;
  onDismiss?: () => void;
}

/** One research job with live progress (polls GET /research/jobs/{id} every 2 s while active). */
export function JobCard({ jobId, initial, onRetried, onDismiss }: JobCardProps) {
  const query = useJob(jobId, initial);
  const cancel = useCancelJob();
  const retry = useRetryJob();
  const job: ResearchJobSummary | undefined = query.data ?? initial;
  const detail: ResearchJobDetail | undefined = query.data;

  if (!job) {
    if (query.isError) {
      return (
        <article className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
          <ErrorBanner error={query.error} onRetry={() => void query.refetch()} title={`Couldn't load JOB-${String(jobId).padStart(6, "0")}`} />
        </article>
      );
    }
    return (
      <article className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900" aria-busy="true">
        <SkeletonText lines={3} />
      </article>
    );
  }

  const active = isActiveJob(job.status);
  const canRetry = job.status === "failed" || job.status === "partial" || job.status === "cancelled";
  const mutationError = cancel.error ?? retry.error;

  return (
    <article
      aria-labelledby={`job-${job.id}-title`}
      className="flex min-w-0 flex-col gap-3 rounded-xl border border-zinc-200 bg-white p-4 shadow-xs dark:border-zinc-800 dark:bg-zinc-900"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
            <StatusBadge type="job" value={job.status} />
            <span className="font-mono">{job.display_id}</span>
            <span>·</span>
            <span>{INPUT_TYPE_LABELS[job.input_type]}</span>
            {job.origin !== "user" && (
              <>
                <span>·</span>
                <span>{JOB_ORIGIN_LABELS[job.origin]}</span>
              </>
            )}
          </div>
          <h3 id={`job-${job.id}-title`} className="mt-1.5 text-sm font-semibold break-words text-zinc-900 dark:text-zinc-100">
            {job.input_text}
          </h3>
          {job.target_company && (
            <Link to={`/companies/${job.target_company.id}`} className="text-xs text-indigo-600 hover:underline dark:text-indigo-400">
              {job.target_company.name}
            </Link>
          )}
        </div>
        {onDismiss && !active && (
          <IconButton label="Remove from this view" size="sm" onClick={onDismiss}>
            <X className="size-4" aria-hidden="true" />
          </IconButton>
        )}
      </div>

      <div className="space-y-1.5">
        <ProgressBar value={job.progress_percent} label={`Progress for ${job.input_text}`} tone={progressTone(job)} animated={job.status === "running"} />
        <div className="flex items-center justify-between gap-2 text-xs">
          <span className="truncate font-medium text-zinc-700 dark:text-zinc-300">{JOB_STEP_LABELS[job.current_step]}</span>
          <span className="text-zinc-500 tabular-nums dark:text-zinc-400">{Math.round(job.progress_percent)}%</span>
        </div>
        {job.current_message && active && (
          <p className="line-clamp-2 text-xs text-zinc-500 dark:text-zinc-400" aria-live="polite">
            {job.current_message}
          </p>
        )}
        {detail?.cancel_requested && active && <p className="text-xs font-medium text-amber-700 dark:text-amber-400">Cancelling at the next checkpoint…</p>}
      </div>

      {job.status === "failed" && job.error_message && (
        <div role="alert" className="flex gap-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-800 dark:bg-red-500/10 dark:text-red-200">
          <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
          <span>
            {job.error_message}
            {job.error_code && <span className="ml-1 font-mono opacity-70">({job.error_code})</span>}
          </span>
        </div>
      )}

      {!active && (
        <>
          <p className="text-xs text-zinc-600 dark:text-zinc-400">
            {pluralize(job.counts.companies, "company", "companies")} · {pluralize(job.counts.contacts, "contact")} ·{" "}
            {pluralize(job.counts.opportunities, "internship")}
            {job.estimated_cost_usd !== null && <> · est. {formatCost(job.estimated_cost_usd)}</>}
            {job.finished_at && (
              <>
                {" "}
                · finished <RelativeTime value={job.finished_at} />
              </>
            )}
          </p>
          {job.summary && <p className="line-clamp-4 text-sm leading-6 whitespace-pre-wrap text-zinc-700 dark:text-zinc-300">{job.summary}</p>}
          {detail && detail.warnings.length > 0 && (
            <Collapsible title={`${detail.warnings.length} ${detail.warnings.length === 1 ? "warning" : "warnings"}`}>
              <ul className="list-disc space-y-1 pl-4 text-xs text-amber-800 dark:text-amber-300">
                {detail.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </Collapsible>
          )}
          {detail && <JobResultChips results={detail.results} />}
        </>
      )}

      {mutationError && <p className="text-xs font-medium text-red-600 dark:text-red-400">{errorMessage(mutationError)}</p>}

      <div className="mt-auto flex flex-wrap items-center gap-2 pt-1">
        {active && (
          <Button
            size="sm"
            onClick={() => cancel.mutate(job.id)}
            loading={cancel.isPending}
            disabled={detail?.cancel_requested}
            icon={<Ban className="size-3.5" aria-hidden="true" />}
          >
            Cancel
          </Button>
        )}
        {canRetry && (
          <Button
            size="sm"
            onClick={() => retry.mutate(job.id, { onSuccess: (newJob) => onRetried?.(newJob) })}
            loading={retry.isPending}
            icon={<RotateCcw className="size-3.5" aria-hidden="true" />}
          >
            Retry
          </Button>
        )}
        <Link
          to={`/research/jobs/${job.id}`}
          className="ml-auto inline-flex items-center gap-0.5 text-sm font-medium text-indigo-600 hover:underline dark:text-indigo-400"
        >
          View details
          <ChevronRight className="size-4" aria-hidden="true" />
        </Link>
      </div>
    </article>
  );
}
