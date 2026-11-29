import type { UseQueryResult } from "@tanstack/react-query";
import { History } from "lucide-react";
import { Link } from "react-router";
import type { FieldChange, Paginated } from "@/api/types";
import { CHANGE_SOURCE_LABELS } from "@/lib/constants";
import { formatValue, humanizeField } from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";
import { RelativeTime } from "./Display";
import { Pagination } from "./Pagination";
import { QueryView } from "./QueryView";

export interface HistoryTableProps {
  query: UseQueryResult<Paginated<FieldChange>>;
  page: number;
  onPageChange: (page: number) => void;
}

/** Field-level change history from `/…/{id}/history`. */
export function HistoryTable({ query, page, onPageChange }: HistoryTableProps) {
  return (
    <QueryView query={query} loading={<TableSkeleton rows={3} columns={4} />} errorClassName="m-4">
      {(data) =>
        data.items.length === 0 ? (
          <EmptyState compact icon={<History className="size-5" aria-hidden="true" />} title="No changes recorded yet." />
        ) : (
          <>
            <TableContainer>
              <Table>
                <THead>
                  <tr>
                    <TH>Field</TH>
                    <TH>Change</TH>
                    <TH>By</TH>
                    <TH>When</TH>
                  </tr>
                </THead>
                <TBody>
                  {data.items.map((c) => (
                    <TR key={c.id}>
                      <TD className="font-medium whitespace-nowrap text-zinc-900 dark:text-zinc-100">
                        {c.field === "*" ? "Record" : humanizeField(c.field)}
                      </TD>
                      <TD className="min-w-64">
                        {c.field === "*" ? (
                          <span>Created</span>
                        ) : (
                          <div className="space-y-0.5 text-xs">
                            <p className="line-clamp-2 text-zinc-500 line-through decoration-zinc-400/60 dark:text-zinc-500">
                              {formatValue(c.old_value)}
                            </p>
                            <p className="line-clamp-3 text-zinc-800 dark:text-zinc-200">{formatValue(c.new_value)}</p>
                          </div>
                        )}
                      </TD>
                      <TD className="whitespace-nowrap">
                        <Badge tone={c.change_source === "user" ? "indigo" : c.change_source === "research" ? "blue" : "gray"}>
                          {CHANGE_SOURCE_LABELS[c.change_source]}
                        </Badge>
                        {c.job_id !== null && (
                          <Link
                            to={`/research/jobs/${c.job_id}`}
                            className="ml-2 text-xs text-indigo-600 hover:underline dark:text-indigo-400"
                          >
                            JOB-{String(c.job_id).padStart(6, "0")}
                          </Link>
                        )}
                      </TD>
                      <TD>
                        <RelativeTime value={c.changed_at} />
                      </TD>
                    </TR>
                  ))}
                </TBody>
              </Table>
            </TableContainer>
            <Pagination
              page={page}
              pages={data.pages}
              total={data.total}
              pageSize={data.page_size}
              onPageChange={onPageChange}
              noun="changes"
            />
          </>
        )
      }
    </QueryView>
  );
}
