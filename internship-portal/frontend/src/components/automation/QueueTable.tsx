import { ListPlus, Play, X } from "lucide-react";
import { Link } from "react-router";
import { useDismissQueueItem, useQueue, useRunQueueItem } from "@/api/hooks/useAutomation";
import { JOB_STATUS_LABELS } from "@/api/labels";
import { QUEUE_STATUS_LABELS } from "@/lib/constants";
import { hostnameOf } from "@/lib/format";
import { useUrlState } from "@/lib/useUrlState";
import { ErrorBanner } from "@/components/common/Banners";
import { Muted, RelativeTime } from "@/components/common/Display";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";

const STATUS_OPTIONS = Object.entries(QUEUE_STATUS_LABELS).map(([value, label]) => ({ value, label }));

export function QueueTable({ canResearch }: { canResearch: boolean }) {
  const { state, setState } = useUrlState({ status: ["pending", "queued"] as string[], page: 1 }, "q_");
  const query = useQueue({ status: state.status, page: state.page, page_size: 10, sort: "-created_at" });
  const run = useRunQueueItem();
  const dismiss = useDismissQueueItem();
  const mutationError = run.error ?? dismiss.error;

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 border-b border-zinc-200 px-4 py-3 sm:px-5 dark:border-zinc-800">
        <MultiSelect className="w-64" label="Status" allText="Any status" options={STATUS_OPTIONS} value={state.status} onChange={(status) => setState({ status })} />
        {!canResearch && <p className="text-xs text-amber-700 dark:text-amber-400">Run now is disabled until ANTHROPIC_API_KEY is configured.</p>}
      </div>
      {mutationError && <ErrorBanner error={mutationError} className="m-4" />}
      <QueryView query={query} loading={<TableSkeleton rows={4} columns={5} />} errorClassName="m-4">
        {(data) =>
          data.items.length === 0 ? (
            <EmptyState
              compact
              icon={<ListPlus className="size-5" aria-hidden="true" />}
              title="The research queue is empty."
              description="Similar companies found during research are added here so you can choose what to research next. Nothing runs automatically."
            />
          ) : (
            <>
              <TableContainer>
                <Table>
                  <caption className="sr-only">Pending research queue</caption>
                  <THead>
                    <tr>
                      <TH>Company</TH>
                      <TH>Reason</TH>
                      <TH>Suggested by</TH>
                      <TH>Status</TH>
                      <TH>Created</TH>
                      <TH>
                        <span className="sr-only">Actions</span>
                      </TH>
                    </tr>
                  </THead>
                  <TBody>
                    {data.items.map((item) => (
                      <TR key={item.id}>
                        <TD className="min-w-44">
                          <Link
                            to={`/companies/${item.company.id}`}
                            className="font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                          >
                            {item.company.name}
                          </Link>
                          {item.company_website && <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">{hostnameOf(item.company_website)}</p>}
                        </TD>
                        <TD className="max-w-sm min-w-56">
                          <span className="line-clamp-3">{item.reason ?? <Muted />}</span>
                        </TD>
                        <TD className="whitespace-nowrap">
                          {item.suggested_by_job_id !== null ? (
                            <Link to={`/research/jobs/${item.suggested_by_job_id}`} className="font-mono text-xs text-indigo-600 hover:underline dark:text-indigo-400">
                              JOB-{String(item.suggested_by_job_id).padStart(6, "0")}
                            </Link>
                          ) : (
                            <Muted />
                          )}
                        </TD>
                        <TD className="whitespace-nowrap">
                          <StatusBadge type="queue" value={item.status} />
                          {item.job_id !== null && (
                            <Link to={`/research/jobs/${item.job_id}`} className="mt-1 block text-xs text-indigo-600 hover:underline dark:text-indigo-400">
                              {item.job_status ? JOB_STATUS_LABELS[item.job_status] : "View job"}
                            </Link>
                          )}
                        </TD>
                        <TD>
                          <RelativeTime value={item.created_at} />
                        </TD>
                        <TD>
                          {item.status === "pending" && (
                            <div className="flex justify-end gap-2">
                              <Button
                                size="xs"
                                variant="primary"
                                disabled={!canResearch}
                                title={canResearch ? undefined : "Add ANTHROPIC_API_KEY to enable research"}
                                loading={run.isPending && run.variables === item.id}
                                onClick={() => run.mutate(item.id)}
                                icon={<Play className="size-3" aria-hidden="true" />}
                              >
                                Run now
                              </Button>
                              <Button
                                size="xs"
                                loading={dismiss.isPending && dismiss.variables === item.id}
                                onClick={() => dismiss.mutate(item.id)}
                                icon={<X className="size-3" aria-hidden="true" />}
                              >
                                Dismiss
                              </Button>
                            </div>
                          )}
                        </TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
              </TableContainer>
              <Pagination
                page={state.page}
                pages={data.pages}
                total={data.total}
                pageSize={data.page_size}
                onPageChange={(page) => setState({ page })}
                noun="queue items"
              />
            </>
          )
        }
      </QueryView>
    </div>
  );
}
