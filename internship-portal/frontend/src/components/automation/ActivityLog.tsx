import { Activity } from "lucide-react";
import { Link } from "react-router";
import { useActivity } from "@/api/hooks/useAutomation";
import type { ActivityEntry, EntityType } from "@/api/types";
import { ACTIVITY_KIND_LABELS } from "@/lib/constants";
import { useUrlState } from "@/lib/useUrlState";
import { RelativeTime } from "@/components/common/Display";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { Badge, type Tone } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { SkeletonText } from "@/components/ui/Skeleton";

const KIND_OPTIONS = Object.entries(ACTIVITY_KIND_LABELS).map(([value, label]) => ({ value, label }));
const ENTITY_PATHS: Record<EntityType, string> = { company: "/companies", contact: "/people", opportunity: "/internships" };

function kindTone(kind: ActivityEntry["kind"]): Tone {
  if (kind.startsWith("job_")) return kind === "job_cancelled" ? "gray" : "blue";
  if (kind.startsWith("queue_")) return "violet";
  if (kind === "record_deleted") return "red";
  if (kind === "outreach_logged") return "green";
  return "gray";
}

export function ActivityLog() {
  const { state, setState } = useUrlState({ kind: [] as string[], page: 1 }, "a_");
  const query = useActivity({ kind: state.kind, page: state.page, page_size: 20 });
  return (
    <div>
      <div className="border-b border-zinc-200 px-4 py-3 sm:px-5 dark:border-zinc-800">
        <MultiSelect className="w-64" label="Kind" options={KIND_OPTIONS} value={state.kind} onChange={(kind) => setState({ kind })} />
      </div>
      <QueryView query={query} loading={<div className="p-5"><SkeletonText lines={6} /></div>} errorClassName="m-4">
        {(data) =>
          data.items.length === 0 ? (
            <EmptyState compact icon={<Activity className="size-5" aria-hidden="true" />} title={state.kind.length ? "No activity of this kind." : "No activity yet."} />
          ) : (
            <>
              <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {data.items.map((a) => (
                  <li key={a.id} className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4 sm:px-5">
                    <div className="min-w-0">
                      <p className="text-sm break-words text-zinc-800 dark:text-zinc-200">{a.message}</p>
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                        <Badge tone={kindTone(a.kind)}>{ACTIVITY_KIND_LABELS[a.kind]}</Badge>
                        {a.job_id !== null && (
                          <Link to={`/research/jobs/${a.job_id}`} className="font-mono text-indigo-600 hover:underline dark:text-indigo-400">
                            JOB-{String(a.job_id).padStart(6, "0")}
                          </Link>
                        )}
                        {a.entity_type && a.entity_id !== null && a.kind !== "record_deleted" && (
                          <Link to={`${ENTITY_PATHS[a.entity_type]}/${a.entity_id}`} className="text-indigo-600 hover:underline dark:text-indigo-400">
                            View {a.entity_type === "opportunity" ? "internship" : a.entity_type}
                          </Link>
                        )}
                      </div>
                    </div>
                    <RelativeTime value={a.created_at} className="shrink-0 text-xs text-zinc-500 dark:text-zinc-400" />
                  </li>
                ))}
              </ul>
              <Pagination
                page={state.page}
                pages={data.pages}
                total={data.total}
                pageSize={data.page_size}
                onPageChange={(page) => setState({ page })}
                noun="events"
              />
            </>
          )
        }
      </QueryView>
    </div>
  );
}
