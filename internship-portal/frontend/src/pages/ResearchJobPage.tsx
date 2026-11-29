import { Ban, CircleAlert, ClipboardList, FileText, Gauge, Layers, ListTree, RotateCcw, ScanSearch, TriangleAlert } from "lucide-react";
import { useNavigate, useParams } from "react-router";
import { useCancelJob, useJob, useRetryJob } from "@/api/hooks/useResearch";
import { INPUT_TYPE_LABELS, JOB_ORIGIN_LABELS, JOB_STEP_LABELS } from "@/api/labels";
import { CLASSIFICATION_METHOD_LABELS, CONFIDENCE_LABELS, isActiveJob, RESEARCH_MODE_LABELS } from "@/lib/constants";
import { formatDateTime, pluralize } from "@/lib/format";
import { errorMessage } from "@/lib/errors";
import { BackLink, Collapsible, DefinitionList, DetailHeader, RelativeTime } from "@/components/common/Display";
import { QueryView } from "@/components/common/QueryView";
import { StatusBadge } from "@/components/common/StatusBadge";
import { JobEventsTimeline, JobUsagePanel, LedgerTable, MarkdownBlock } from "@/components/research/JobDetailParts";
import { JobResultsGrouped } from "@/components/research/JobResults";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { CardSkeleton } from "@/components/ui/Skeleton";

export default function ResearchJobPage() {
  const { id } = useParams();
  const jobId = Number(id);
  const navigate = useNavigate();
  const query = useJob(Number.isFinite(jobId) ? jobId : null);
  const cancel = useCancelJob();
  const retry = useRetryJob();

  return (
    <div className="space-y-6">
      <BackLink to="/research">Research Workspace</BackLink>
      <QueryView
        query={query}
        loading={
          <div className="space-y-6">
            <CardSkeleton />
            <CardSkeleton />
          </div>
        }
      >
        {(job) => {
          const active = isActiveJob(job.status);
          const canRetry = job.status === "failed" || job.status === "partial" || job.status === "cancelled";
          const c = job.classification;
          return (
            <>
              <DetailHeader
                eyebrow={
                  <>
                    <span className="font-mono">{job.display_id}</span> · {JOB_ORIGIN_LABELS[job.origin]} · created{" "}
                    <RelativeTime value={job.created_at} />
                  </>
                }
                title={job.input_text}
                badges={
                  <>
                    <StatusBadge type="job" value={job.status} />
                    <Badge tone="indigo">{INPUT_TYPE_LABELS[job.input_type]}</Badge>
                    <Badge tone="gray">{RESEARCH_MODE_LABELS[job.mode]}</Badge>
                    {job.attempts > 1 && <Badge tone="amber">Attempt {job.attempts}</Badge>}
                  </>
                }
                actions={
                  <>
                    {active && (
                      <Button
                        onClick={() => cancel.mutate(job.id)}
                        loading={cancel.isPending}
                        disabled={job.cancel_requested}
                        icon={<Ban className="size-4" aria-hidden="true" />}
                      >
                        {job.cancel_requested ? "Cancelling…" : "Cancel"}
                      </Button>
                    )}
                    {canRetry && (
                      <Button
                        variant="primary"
                        onClick={() => retry.mutate(job.id, { onSuccess: (newJob) => navigate(`/research/jobs/${newJob.id}`) })}
                        loading={retry.isPending}
                        icon={<RotateCcw className="size-4" aria-hidden="true" />}
                      >
                        Retry
                      </Button>
                    )}
                  </>
                }
              />
              {(cancel.error || retry.error) && (
                <p className="text-sm font-medium text-red-600 dark:text-red-400">{errorMessage(cancel.error ?? retry.error)}</p>
              )}

              <Card>
                <CardBody className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                    <span className="font-medium text-zinc-800 dark:text-zinc-200">{JOB_STEP_LABELS[job.current_step]}</span>
                    <span className="text-zinc-500 tabular-nums dark:text-zinc-400">{Math.round(job.progress_percent)}%</span>
                  </div>
                  <ProgressBar
                    value={job.progress_percent}
                    label="Job progress"
                    animated={job.status === "running"}
                    tone={job.status === "failed" ? "red" : job.status === "partial" ? "amber" : job.status === "succeeded" ? "green" : job.status === "cancelled" ? "gray" : "indigo"}
                  />
                  {job.current_message && <p className="text-sm text-zinc-500 dark:text-zinc-400" aria-live="polite">{job.current_message}</p>}
                  {job.status === "failed" && job.error_message && (
                    <div role="alert" className="flex gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800 dark:bg-red-500/10 dark:text-red-200">
                      <CircleAlert className="size-4 shrink-0" aria-hidden="true" />
                      <span>
                        {job.error_message} {job.error_code && <span className="font-mono text-xs opacity-70">({job.error_code})</span>}
                      </span>
                    </div>
                  )}
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">
                    Started {formatDateTime(job.started_at)} · Finished {formatDateTime(job.finished_at)} ·{" "}
                    {pluralize(job.counts.companies, "company", "companies")}, {pluralize(job.counts.contacts, "contact")},{" "}
                    {pluralize(job.counts.opportunities, "internship")}
                  </p>
                </CardBody>
              </Card>

              <div className="grid gap-6 lg:grid-cols-3">
                <div className="min-w-0 space-y-6 lg:col-span-2">
                  <Card>
                    <CardHeader title="Summary" icon={<FileText className="size-4" aria-hidden="true" />} />
                    <CardBody className="space-y-4">
                      {job.summary ? (
                        <p className="text-sm leading-6 whitespace-pre-wrap text-zinc-700 dark:text-zinc-300">{job.summary}</p>
                      ) : (
                        <p className="text-sm text-zinc-400 italic dark:text-zinc-500">
                          {active ? "The AI summary appears when the job finishes." : "No summary was produced."}
                        </p>
                      )}
                      {job.pending_tasks.length > 0 && (
                        <div>
                          <h3 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">
                            <ClipboardList className="size-3.5" aria-hidden="true" /> Pending tasks
                          </h3>
                          <ul className="list-disc space-y-1 pl-5 text-sm text-zinc-700 dark:text-zinc-300">
                            {job.pending_tasks.map((t, i) => (
                              <li key={i}>{t}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                      {job.warnings.length > 0 && (
                        <div>
                          <h3 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-amber-700 uppercase dark:text-amber-400">
                            <TriangleAlert className="size-3.5" aria-hidden="true" /> Warnings
                          </h3>
                          <ul className="list-disc space-y-1 pl-5 text-sm text-amber-800 dark:text-amber-300">
                            {job.warnings.map((w, i) => (
                              <li key={i}>{w}</li>
                            ))}
                          </ul>
                        </div>
                      )}
                    </CardBody>
                  </Card>

                  <Card>
                    <CardHeader title="Results" description="Records this job created or updated" icon={<Layers className="size-4" aria-hidden="true" />} />
                    <CardBody>
                      <JobResultsGrouped results={job.results} />
                    </CardBody>
                  </Card>

                  <Card>
                    <CardHeader title="Research reports" description="Raw notes from the research stages (plain text)" icon={<FileText className="size-4" aria-hidden="true" />} />
                    <CardBody className="space-y-3">
                      <Collapsible title="Company research report">
                        <MarkdownBlock text={job.report_company} />
                      </Collapsible>
                      <Collapsible title="People research report">
                        <MarkdownBlock text={job.report_people} />
                      </Collapsible>
                    </CardBody>
                  </Card>

                  <Card>
                    <CardHeader
                      title="Sources retrieved"
                      description="Source ledger: every page the research tools actually retrieved"
                      icon={<ScanSearch className="size-4" aria-hidden="true" />}
                    />
                    <LedgerTable ledger={job.ledger} />
                  </Card>
                </div>

                <div className="min-w-0 space-y-6">
                  <Card>
                    <CardHeader title="Timeline" icon={<ListTree className="size-4" aria-hidden="true" />} />
                    <CardBody className="max-h-[36rem] overflow-y-auto">
                      <JobEventsTimeline events={job.events} />
                    </CardBody>
                  </Card>
                  <Card>
                    <CardHeader title="Usage & cost" icon={<Gauge className="size-4" aria-hidden="true" />} />
                    <CardBody>
                      <JobUsagePanel usage={job.usage} />
                    </CardBody>
                  </Card>
                  <Card>
                    <CardHeader title="Classification" icon={<ScanSearch className="size-4" aria-hidden="true" />} />
                    <CardBody>
                      <DefinitionList
                        className="sm:grid-cols-1"
                        items={[
                          { label: "Method", value: CLASSIFICATION_METHOD_LABELS[job.classification_method] },
                          { label: "Confidence", value: c.confidence ? CONFIDENCE_LABELS[c.confidence] : null },
                          { label: "Company", value: c.company_name },
                          { label: "Person", value: c.person_name ?? c.name_guess },
                          { label: "Role", value: c.role_title },
                          { label: "Location hint", value: c.location_hint },
                          { label: "URL", value: c.url },
                          { label: "LinkedIn slug / job ID", value: c.linkedin_slug ?? c.linkedin_job_id },
                          { label: "Explanation", value: c.explanation },
                        ].filter((item) => item.value !== null && item.value !== undefined)}
                      />
                    </CardBody>
                  </Card>
                </div>
              </div>
            </>
          );
        }}
      </QueryView>
    </div>
  );
}
