import clsx from "clsx";
import { Briefcase, Building2, User } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { EntityType, JobResultEntity, ResearchJobDetail } from "@/api/types";
import { RESULT_ACTION_LABELS } from "@/lib/constants";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { StatusBadge } from "@/components/common/StatusBadge";

const PATHS: Record<EntityType, string> = { company: "/companies", contact: "/people", opportunity: "/internships" };
const ICONS: Record<EntityType, ReactNode> = {
  company: <Building2 className="size-3.5 shrink-0" aria-hidden="true" />,
  contact: <User className="size-3.5 shrink-0" aria-hidden="true" />,
  opportunity: <Briefcase className="size-3.5 shrink-0" aria-hidden="true" />,
};

function ResultChip({ result }: { result: JobResultEntity }) {
  const inner = (
    <>
      {ICONS[result.entity_type]}
      <span className="truncate">{result.label}</span>
      <span className="text-[10px] font-semibold tracking-wide uppercase opacity-70">{RESULT_ACTION_LABELS[result.action]}</span>
    </>
  );
  const cls =
    "inline-flex max-w-full items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset transition-colors";
  if (!result.exists) {
    return (
      <span className={clsx(cls, "bg-zinc-50 text-zinc-400 line-through ring-zinc-200 dark:bg-zinc-900 dark:ring-zinc-800")} title="Deleted since">
        {inner}
      </span>
    );
  }
  return (
    <Link
      to={`${PATHS[result.entity_type]}/${result.entity_id}`}
      className={clsx(
        cls,
        "bg-white text-zinc-700 ring-zinc-300 hover:bg-indigo-50 hover:text-indigo-700 hover:ring-indigo-300 dark:bg-zinc-900 dark:text-zinc-300 dark:ring-zinc-700 dark:hover:bg-indigo-500/10 dark:hover:text-indigo-300",
      )}
    >
      {inner}
    </Link>
  );
}

/** Compact chips linking to the companies/contacts/opportunities a job touched. */
export function JobResultChips({ results }: { results: ResearchJobDetail["results"] }) {
  const all = [...results.companies, ...results.contacts, ...results.opportunities];
  if (all.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label="Discovered records">
      {all.map((r) => (
        <li key={`${r.entity_type}-${r.entity_id}`} className="max-w-full">
          <ResultChip result={r} />
        </li>
      ))}
    </ul>
  );
}

/** Full results grouped by type (job detail page). */
export function JobResultsGrouped({ results }: { results: ResearchJobDetail["results"] }) {
  const groups: { title: string; items: JobResultEntity[] }[] = [
    { title: "Companies", items: results.companies },
    { title: "Contacts", items: results.contacts },
    { title: "Internships", items: results.opportunities },
  ];
  return (
    <div className="space-y-5">
      {groups.map((g) => (
        <div key={g.title} className="min-w-0">
          <h3 className="mb-2 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">
            {g.title} <span className="tabular-nums">({g.items.length})</span>
          </h3>
          {g.items.length === 0 ? (
            <p className="text-sm text-zinc-400 dark:text-zinc-500">None</p>
          ) : (
            <ul className="grid gap-2 sm:grid-cols-2">
              {g.items.map((r) => (
                <li key={r.entity_id} className="min-w-0 rounded-lg border border-zinc-200 px-3 py-2 dark:border-zinc-800">
                  <div className="flex items-start justify-between gap-2">
                    {r.exists ? (
                      <Link
                        to={`${PATHS[r.entity_type]}/${r.entity_id}`}
                        className="min-w-0 truncate text-sm font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                      >
                        {r.label}
                      </Link>
                    ) : (
                      <span className="min-w-0 truncate text-sm text-zinc-400 line-through" title="Deleted since">
                        {r.label}
                      </span>
                    )}
                    <ScoreBadge score={r.score} label={r.entity_type === "company" ? "Priority" : "Relevance"} />
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-2">
                    <StatusBadge type="action" value={r.action} />
                    {r.subtitle && <span className="truncate text-xs text-zinc-500 dark:text-zinc-400">{r.subtitle}</span>}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}
