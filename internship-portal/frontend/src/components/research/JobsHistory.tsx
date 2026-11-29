import { History } from "lucide-react";
import { Link } from "react-router";
import { useJobs } from "@/api/hooks/useResearch";
import { INPUT_TYPE_LABELS, JOB_ORIGIN_LABELS, JOB_STATUS_LABELS, JOB_STEP_LABELS } from "@/api/labels";
import { formatCost, pluralize } from "@/lib/format";
import { useUrlState } from "@/lib/useUrlState";
import { RelativeTime } from "@/components/common/Display";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { SearchInput } from "@/components/common/SearchInput";
import { SortableHeader } from "@/components/common/SortableHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button } from "@/components/ui/Button";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Label } from "@/components/ui/Input";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";

const statusOptions = Object.entries(JOB_STATUS_LABELS).map(([value, label]) => ({ value, label }));
const typeOptions = Object.entries(INPUT_TYPE_LABELS).map(([value, label]) => ({ value, label }));
const originOptions = Object.entries(JOB_ORIGIN_LABELS).map(([value, label]) => ({ value, label }));

export interface JobsHistoryProps {
  /** URL namespace so several lists can live on one page. */
  prefix: string;
  /** Show input-type / origin / date filters (Automation Centre). */
  extendedFilters?: boolean;
  pageSize?: number;
}

/** Research history (`GET /research/jobs`), polled while any listed job is active. */
export function JobsHistory({ prefix, extendedFilters = false, pageSize = 10 }: JobsHistoryProps) {
  const { state, setState, reset, isFiltered } = useUrlState(
    {
      q: "",
      status: [] as string[],
      input_type: [] as string[],
      origin: [] as string[],
      created_from: "",
      created_to: "",
      sort: "-created_at",
      page: 1,
    },
    prefix,
  );
  const query = useJobs({
    q: state.q,
    status: state.status,
    input_type: state.input_type,
    origin: state.origin,
    created_from: state.created_from,
    created_to: state.created_to,
    sort: state.sort,
    page: state.page,
    page_size: pageSize,
  });

  return (
    <div>
      <div className="grid gap-3 border-b border-zinc-200 px-4 py-3 sm:grid-cols-2 sm:px-5 lg:grid-cols-4 dark:border-zinc-800">
        <SearchInput
          label="Search research history"
          placeholder="Search inputs and summaries"
          value={state.q}
          onChange={(q) => setState({ q }, { replace: true })}
        />
        <MultiSelect label="Status" options={statusOptions} value={state.status} onChange={(status) => setState({ status })} />
        {extendedFilters && (
          <>
            <MultiSelect label="Input type" options={typeOptions} value={state.input_type} onChange={(input_type) => setState({ input_type })} />
            <MultiSelect label="Origin" options={originOptions} value={state.origin} onChange={(origin) => setState({ origin })} />
            <div className="flex items-end gap-2 sm:col-span-2">
              <div className="min-w-0 flex-1">
                <Label htmlFor={`${prefix}from`}>Created from</Label>
                <Input
                  id={`${prefix}from`}
                  type="date"
                  value={state.created_from}
                  onChange={(e) => setState({ created_from: e.target.value })}
                  className="mt-1"
                />
              </div>
              <div className="min-w-0 flex-1">
                <Label htmlFor={`${prefix}to`}>Created to</Label>
                <Input
                  id={`${prefix}to`}
                  type="date"
                  value={state.created_to}
                  onChange={(e) => setState({ created_to: e.target.value })}
                  className="mt-1"
                />
              </div>
            </div>
          </>
        )}
        {isFiltered && (
          <div className="flex items-end">
            <Button variant="ghost" size="sm" onClick={reset}>
              Clear filters
            </Button>
          </div>
        )}
      </div>
      <QueryView query={query} loading={<TableSkeleton rows={4} columns={5} />} errorClassName="m-4">
        {(data) =>
          data.items.length === 0 ? (
            <EmptyState
              compact
              icon={<History className="size-5" aria-hidden="true" />}
              title={isFiltered ? "No research jobs match these filters." : "No research jobs yet."}
              action={
                isFiltered && (
                  <Button size="sm" onClick={reset}>
                    Clear filters
                  </Button>
                )
              }
            />
          ) : (
            <>
              <TableContainer>
                <Table>
                  <THead>
                    <tr>
                      <TH>Input</TH>
                      <SortableHeader field="status" sort={state.sort} onSort={(sort) => setState({ sort })}>
                        Status
                      </SortableHeader>
                      <TH>Results</TH>
                      <TH>Cost</TH>
                      <SortableHeader field="created_at" sort={state.sort} onSort={(sort) => setState({ sort })} defaultDirection="desc">
                        Created
                      </SortableHeader>
                      <SortableHeader field="finished_at" sort={state.sort} onSort={(sort) => setState({ sort })} defaultDirection="desc">
                        Finished
                      </SortableHeader>
                    </tr>
                  </THead>
                  <TBody>
                    {data.items.map((j) => (
                      <TR key={j.id}>
                        <TD className="max-w-xs min-w-52">
                          <Link
                            to={`/research/jobs/${j.id}`}
                            className="line-clamp-2 font-medium break-words text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                          >
                            {j.input_text}
                          </Link>
                          <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                            <span className="font-mono">{j.display_id}</span> · {INPUT_TYPE_LABELS[j.input_type]}
                            {j.origin !== "user" && <> · {JOB_ORIGIN_LABELS[j.origin]}</>}
                          </p>
                        </TD>
                        <TD className="min-w-40">
                          <StatusBadge type="job" value={j.status} />
                          {(j.status === "running" || j.status === "queued") && (
                            <div className="mt-2 w-36">
                              <ProgressBar value={j.progress_percent} label={`Progress for ${j.input_text}`} animated={j.status === "running"} />
                              <p className="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">{JOB_STEP_LABELS[j.current_step]}</p>
                            </div>
                          )}
                          {j.status === "failed" && j.error_message && (
                            <p className="mt-1 line-clamp-2 max-w-56 text-xs text-red-600 dark:text-red-400">{j.error_message}</p>
                          )}
                        </TD>
                        <TD className="text-xs whitespace-nowrap">
                          {pluralize(j.counts.companies, "company", "companies")}
                          <br />
                          {pluralize(j.counts.contacts, "contact")} · {pluralize(j.counts.opportunities, "internship")}
                        </TD>
                        <TD className="whitespace-nowrap tabular-nums">{formatCost(j.estimated_cost_usd)}</TD>
                        <TD>
                          <RelativeTime value={j.created_at} />
                        </TD>
                        <TD>
                          <RelativeTime value={j.finished_at} />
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
                noun="jobs"
              />
            </>
          )
        }
      </QueryView>
    </div>
  );
}
