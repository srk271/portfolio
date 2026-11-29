import clsx from "clsx";
import { CircleAlert, Info, TriangleAlert } from "lucide-react";
import { JOB_STEP_LABELS, SOURCE_TYPE_LABELS } from "@/api/labels";
import type { JobUsage, LedgerEntry, ResearchJobEvent } from "@/api/types";
import { LEDGER_KIND_LABELS } from "@/lib/constants";
import { formatCost, formatDateTime, formatNumber, hostnameOf, relativeTime } from "@/lib/format";
import { DefinitionList } from "@/components/common/Display";
import { ExternalLink } from "@/components/common/ExternalLink";
import { Badge } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";

const LEVEL_ICON = {
  info: <Info className="size-4 text-sky-500" aria-label="Info" />,
  warning: <TriangleAlert className="size-4 text-amber-500" aria-label="Warning" />,
  error: <CircleAlert className="size-4 text-red-500" aria-label="Error" />,
};

export function JobEventsTimeline({ events }: { events: ResearchJobEvent[] }) {
  if (events.length === 0) return <EmptyState compact title="No events yet" description="Progress events appear once the worker picks up the job." />;
  return (
    <ol className="relative space-y-0">
      {events.map((e, i) => (
        <li key={e.id} className="relative flex gap-3 pb-4">
          {i < events.length - 1 && <span className="absolute top-6 bottom-0 left-2 w-px bg-zinc-200 dark:bg-zinc-800" aria-hidden="true" />}
          <span className="relative z-10 mt-0.5 rounded-full bg-white dark:bg-zinc-900">{LEVEL_ICON[e.level]}</span>
          <div className="min-w-0 flex-1">
            <p
              className={clsx(
                "text-sm break-words",
                e.level === "error" ? "text-red-700 dark:text-red-300" : e.level === "warning" ? "text-amber-800 dark:text-amber-300" : "text-zinc-800 dark:text-zinc-200",
              )}
            >
              {e.message}
            </p>
            <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
              {JOB_STEP_LABELS[e.step]}
              {e.progress_percent !== null && <> · {Math.round(e.progress_percent)}%</>} ·{" "}
              <time dateTime={e.created_at} title={formatDateTime(e.created_at)}>
                {relativeTime(e.created_at)}
              </time>
            </p>
          </div>
        </li>
      ))}
    </ol>
  );
}

export function JobUsagePanel({ usage }: { usage: JobUsage }) {
  return (
    <DefinitionList
      items={[
        { label: "Model", value: usage.model ? <code className="font-mono text-xs">{usage.model}</code> : null, wide: true },
        { label: "Estimated cost", value: formatCost(usage.estimated_cost_usd) },
        { label: "Input tokens", value: formatNumber(usage.input_tokens) },
        { label: "Output tokens", value: formatNumber(usage.output_tokens) },
        { label: "Cache writes", value: formatNumber(usage.cache_creation_input_tokens) },
        { label: "Cache reads", value: formatNumber(usage.cache_read_input_tokens) },
        { label: "Web searches", value: formatNumber(usage.web_search_requests) },
        { label: "Web fetches", value: formatNumber(usage.web_fetch_requests) },
      ]}
    />
  );
}

export function LedgerTable({ ledger }: { ledger: LedgerEntry[] }) {
  if (ledger.length === 0) return <EmptyState compact title="No sources retrieved" description="Sources appear after the research stages run web searches and fetches." />;
  return (
    <TableContainer>
      <Table>
        <THead>
          <tr>
            <TH>ID</TH>
            <TH>Source</TH>
            <TH>Kind</TH>
            <TH>Type</TH>
          </tr>
        </THead>
        <TBody>
          {ledger.map((s) => (
            <TR key={s.id}>
              <TD className="font-mono text-xs">{s.id}</TD>
              <TD className="max-w-md min-w-64">
                <ExternalLink href={s.url} className="max-w-full font-medium">
                  {s.title || hostnameOf(s.url)}
                </ExternalLink>
                <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">{s.url}</p>
                {s.snippets[0] && <p className="mt-1 line-clamp-2 text-xs text-zinc-600 dark:text-zinc-400">“{s.snippets[0]}”</p>}
              </TD>
              <TD>
                <div className="flex flex-wrap gap-1">
                  {s.kinds.map((k) => (
                    <Badge key={k} tone="gray">
                      {LEDGER_KIND_LABELS[k]}
                    </Badge>
                  ))}
                </div>
              </TD>
              <TD className="whitespace-nowrap">{SOURCE_TYPE_LABELS[s.source_type]}</TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </TableContainer>
  );
}

/** Raw research report (web-derived) — rendered as plain preformatted text, never HTML. */
export function MarkdownBlock({ text }: { text: string | null }) {
  if (!text) return <p className="text-sm text-zinc-400 italic dark:text-zinc-500">Not available for this job.</p>;
  return (
    <pre className="max-h-[32rem] overflow-auto rounded-lg bg-zinc-50 p-4 font-mono text-xs leading-5 whitespace-pre-wrap text-zinc-800 dark:bg-zinc-950 dark:text-zinc-300">
      {text}
    </pre>
  );
}
