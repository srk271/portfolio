import { History, ListChecks, SkipForward, Telescope } from "lucide-react";
import { useCallback, useState } from "react";
import { Link } from "react-router";
import { isNotConfiguredError } from "@/api/client";
import { useCreateJobs } from "@/api/hooks/useResearch";
import { useSettings } from "@/api/hooks/useSettings";
import type { ResearchJobSummary, SkippedLine } from "@/api/types";
import { SKIP_REASON_LABELS } from "@/lib/constants";
import { readSession, writeSession } from "@/lib/storage";
import { Banner, ErrorBanner, NotConfiguredBanner } from "@/components/common/Banners";
import { JobCard } from "@/components/research/JobCard";
import { JobsHistory } from "@/components/research/JobsHistory";
import { ResearchInputBox } from "@/components/research/ResearchInputBox";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";

const SESSION_KEY = "research.sessionJobs";

interface SessionJob {
  id: number;
  initial?: ResearchJobSummary;
}

function useSessionJobs() {
  const [jobs, setJobs] = useState<SessionJob[]>(() => readSession<number[]>(SESSION_KEY, []).map((id) => ({ id })));
  const persist = (next: SessionJob[]) => {
    writeSession(
      SESSION_KEY,
      next.map((j) => j.id),
    );
    return next;
  };
  const add = useCallback((newJobs: ResearchJobSummary[]) => {
    setJobs((prev) => {
      const ids = new Set(newJobs.map((j) => j.id));
      return persist([...newJobs.map((j) => ({ id: j.id, initial: j })), ...prev.filter((j) => !ids.has(j.id))].slice(0, 40));
    });
  }, []);
  const remove = useCallback((id: number) => setJobs((prev) => persist(prev.filter((j) => j.id !== id))), []);
  const clear = useCallback(() => setJobs(() => persist([])), []);
  return { jobs, add, remove, clear };
}

export default function ResearchPage() {
  const settings = useSettings();
  const create = useCreateJobs();
  const session = useSessionJobs();
  const [skipped, setSkipped] = useState<SkippedLine[]>([]);
  const [lastBatchEmpty, setLastBatchEmpty] = useState(false);

  const notConfigured = settings.data?.anthropic.configured === false;
  const maxInputs = settings.data?.research_limits.max_inputs_per_batch ?? null;

  const submit = (text: string) => {
    create.mutate(text, {
      onSuccess: (res) => {
        setSkipped(res.skipped);
        setLastBatchEmpty(res.jobs.length === 0);
        session.add(res.jobs);
      },
    });
  };

  return (
    <div className="space-y-6">
      {notConfigured && <NotConfiguredBanner hint={settings.data?.anthropic.setup_hint} />}

      <Card>
        <CardHeader
          title="New research"
          description="Classification preview is free and rule-based; research runs in the background, so you can leave this page."
          icon={<Telescope className="size-4" aria-hidden="true" />}
        />
        <CardBody>
          <ResearchInputBox
            onSubmit={submit}
            submitting={create.isPending}
            disabled={notConfigured}
            disabledReason={notConfigured ? "Add ANTHROPIC_API_KEY to enable research." : undefined}
            maxInputs={maxInputs}
          />
          {create.isError && (
            <div className="mt-4">
              {isNotConfiguredError(create.error) ? (
                <NotConfiguredBanner message={create.error.message} />
              ) : (
                <ErrorBanner error={create.error} title="Research could not be started" />
              )}
            </div>
          )}
        </CardBody>
      </Card>

      {skipped.length > 0 && (
        <Banner
          tone="warning"
          icon={<SkipForward className="size-5 shrink-0 text-amber-500" aria-hidden="true" />}
          title={`${skipped.length} ${skipped.length === 1 ? "line was" : "lines were"} skipped${lastBatchEmpty ? " — no new jobs were created" : ""}`}
          actions={
            <Button size="sm" variant="ghost" onClick={() => setSkipped([])}>
              Dismiss
            </Button>
          }
        >
          <ul className="space-y-1">
            {skipped.map((s) => (
              <li key={`${s.line_number}-${s.text}`}>
                <span className="font-medium">Line {s.line_number}:</span> <span className="break-words">{s.text}</span> —{" "}
                {SKIP_REASON_LABELS[s.reason]}
                {s.existing_job_id !== null && (
                  <>
                    {" "}
                    (
                    <Link to={`/research/jobs/${s.existing_job_id}`} className="underline">
                      view job
                    </Link>
                    )
                  </>
                )}
              </li>
            ))}
          </ul>
        </Banner>
      )}

      {session.jobs.length > 0 && (
        <section aria-labelledby="session-jobs-heading" className="space-y-3">
          <div className="flex items-center justify-between gap-3">
            <h2 id="session-jobs-heading" className="flex items-center gap-2 text-sm font-semibold text-zinc-900 dark:text-zinc-100">
              <ListChecks className="size-4 text-zinc-400" aria-hidden="true" />
              Jobs from this session
            </h2>
            <Button size="sm" variant="ghost" onClick={session.clear}>
              Clear list
            </Button>
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            {session.jobs.map((j) => (
              <JobCard
                key={j.id}
                jobId={j.id}
                initial={j.initial}
                onRetried={(job) => session.add([job])}
                onDismiss={() => session.remove(j.id)}
              />
            ))}
          </div>
        </section>
      )}

      <Card>
        <CardHeader
          title="Recent research"
          description="Every research job, newest first. Click a job for its timeline, sources and cost."
          icon={<History className="size-4" aria-hidden="true" />}
        />
        <JobsHistory prefix="h_" />
      </Card>
    </div>
  );
}
