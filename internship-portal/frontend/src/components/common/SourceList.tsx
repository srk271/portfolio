import { FileSearch } from "lucide-react";
import { Link } from "react-router";
import { SOURCE_TYPE_LABELS } from "@/api/labels";
import type { SourceRef } from "@/api/types";
import { formatDate, hostnameOf, humanizeField } from "@/lib/format";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { ExternalLink } from "./ExternalLink";

/** Sources grouped by the field they support; "*" = evidence the record exists. */
export function SourceList({ sources }: { sources: SourceRef[] }) {
  if (sources.length === 0) {
    return (
      <EmptyState
        compact
        icon={<FileSearch className="size-5" aria-hidden="true" />}
        title="No sources recorded"
        description="Sources are attached when research saves a fact."
      />
    );
  }
  const groups = new Map<string, SourceRef[]>();
  for (const s of sources) {
    const key = s.field || "*";
    groups.set(key, [...(groups.get(key) ?? []), s]);
  }
  const ordered = [...groups.entries()].sort(([a], [b]) => (a === "*" ? -1 : b === "*" ? 1 : a.localeCompare(b)));
  return (
    <div className="space-y-5">
      {ordered.map(([field, items]) => (
        <div key={field}>
          <h3 className="mb-2 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">
            {field === "*" ? "Record evidence" : humanizeField(field)}
          </h3>
          <ul className="space-y-2">
            {items.map((s) => (
              <li key={s.id} className="rounded-lg border border-zinc-200 px-3 py-2.5 dark:border-zinc-800">
                <div className="flex flex-wrap items-center gap-2">
                  <ExternalLink href={s.url} className="max-w-full text-sm font-medium">
                    {s.title || hostnameOf(s.url)}
                  </ExternalLink>
                  <Badge tone="gray">{SOURCE_TYPE_LABELS[s.source_type]}</Badge>
                </div>
                <p className="mt-1 truncate text-xs text-zinc-500 dark:text-zinc-400">{hostnameOf(s.url)}</p>
                {s.snippet && (
                  <p className="mt-1.5 line-clamp-3 text-xs leading-5 text-zinc-600 dark:text-zinc-400">“{s.snippet}”</p>
                )}
                <p className="mt-1.5 text-xs text-zinc-500 dark:text-zinc-400">
                  Last verified {formatDate(s.retrieved_at)}
                  {s.page_age && <> · page age {s.page_age}</>}
                  {s.job_id !== null && (
                    <>
                      {" · "}
                      <Link to={`/research/jobs/${s.job_id}`} className="text-indigo-600 hover:underline dark:text-indigo-400">
                        JOB-{String(s.job_id).padStart(6, "0")}
                      </Link>
                    </>
                  )}
                </p>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
