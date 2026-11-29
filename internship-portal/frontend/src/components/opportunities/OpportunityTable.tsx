import clsx from "clsx";
import { ChevronRight, EyeOff } from "lucide-react";
import { Fragment, useState } from "react";
import { Link } from "react-router";
import { DOMAIN_LABELS, SEASON_LABELS } from "@/api/labels";
import type { OpportunitySummary } from "@/api/types";
import { Muted, RelativeTime } from "@/components/common/Display";
import { ExternalLink } from "@/components/common/ExternalLink";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { SortableHeader } from "@/components/common/SortableHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Badge } from "@/components/ui/Badge";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";
import { DeadlineBadge } from "./DeadlineBadge";
import { ApplicationStatusSelect, OpportunityExpandedRow } from "./OpportunityParts";

export interface OpportunityTableProps {
  opportunities: OpportunitySummary[];
  sort?: string;
  onSort?: (sort: string) => void;
  showCompany?: boolean;
}

function Header({ field, label, sort, onSort, desc }: { field: string; label: string; sort?: string; onSort?: (s: string) => void; desc?: boolean }) {
  if (!sort || !onSort) return <TH>{label}</TH>;
  return (
    <SortableHeader field={field} sort={sort} onSort={onSort} defaultDirection={desc ? "desc" : "asc"}>
      {label}
    </SortableHeader>
  );
}

/** Internship table; each row expands to show JD, qualifications, skills and status evidence. */
export function OpportunityTable({ opportunities, sort, onSort, showCompany = true }: OpportunityTableProps) {
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const toggle = (id: number) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  const colCount = showCompany ? 12 : 11;

  return (
    <TableContainer>
      <Table>
        <caption className="sr-only">Internships</caption>
        <THead>
          <tr>
            <TH className="w-8">
              <span className="sr-only">Expand</span>
            </TH>
            <Header field="title" label="Title" sort={sort} onSort={onSort} />
            {showCompany && <Header field="company_name" label="Company" sort={sort} onSort={onSort} />}
            <TH>Domain</TH>
            <Header field="status" label="Status" sort={sort} onSort={onSort} />
            <Header field="deadline" label="Deadline" sort={sort} onSort={onSort} />
            <TH>Location</TH>
            <TH>Stipend</TH>
            <Header field="relevance_score" label="Relevance" sort={sort} onSort={onSort} desc />
            <TH>Apply</TH>
            <TH>Application</TH>
            <Header field="last_checked_at" label="Last checked" sort={sort} onSort={onSort} desc />
          </tr>
        </THead>
        <TBody>
          {opportunities.map((o) => {
            const isOpen = expanded.has(o.id);
            return (
              <Fragment key={o.id}>
                <TR className={clsx(!o.shortlisted && "bg-zinc-50/60 dark:bg-zinc-900/40")}>
                  <TD className="pr-0">
                    <button
                      type="button"
                      onClick={() => toggle(o.id)}
                      aria-expanded={isOpen}
                      aria-controls={`opp-${o.id}-details`}
                      aria-label={`${isOpen ? "Hide" : "Show"} details for ${o.title}`}
                      className="rounded p-0.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                    >
                      <ChevronRight className={clsx("size-4 transition-transform", isOpen && "rotate-90")} aria-hidden="true" />
                    </button>
                  </TD>
                  <TD className="max-w-xs min-w-52">
                    <Link
                      to={`/internships/${o.id}`}
                      className="font-medium break-words text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                    >
                      {o.title}
                    </Link>
                    <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-zinc-500 dark:text-zinc-400">
                      {o.season !== "unspecified" && <span>{SEASON_LABELS[o.season]}</span>}
                      {o.duration && <span>· {o.duration}</span>}
                      {!o.shortlisted && (
                        <Badge tone="gray" icon={<EyeOff className="size-3" aria-hidden="true" />}>
                          Below shortlist threshold
                        </Badge>
                      )}
                    </div>
                  </TD>
                  {showCompany && (
                    <TD className="min-w-36">
                      <Link to={`/companies/${o.company.id}`} className="hover:text-indigo-600 hover:underline dark:hover:text-indigo-400">
                        {o.company.name}
                      </Link>
                    </TD>
                  )}
                  <TD className="whitespace-nowrap">{DOMAIN_LABELS[o.domain]}</TD>
                  <TD>
                    <StatusBadge type="opportunity" value={o.status} />
                  </TD>
                  <TD>
                    <DeadlineBadge deadline={o.deadline} deadlineText={o.deadline_text} daysUntil={o.days_until_deadline} />
                  </TD>
                  <TD className="min-w-28">{o.location ?? <Muted />}</TD>
                  <TD className="min-w-24">{o.stipend ?? <Muted />}</TD>
                  <TD>
                    <ScoreBadge score={o.relevance_score} explanation={o.relevance_explanation} label="Relevance" />
                  </TD>
                  <TD>
                    {o.application_url ? (
                      <ExternalLink href={o.application_url} className="text-sm font-medium whitespace-nowrap">
                        Apply
                      </ExternalLink>
                    ) : (
                      <Muted />
                    )}
                  </TD>
                  <TD>
                    <ApplicationStatusSelect opportunity={o} />
                  </TD>
                  <TD className="whitespace-nowrap">
                    <RelativeTime value={o.last_checked_at} />
                    {o.is_stale && (
                      <Badge tone="amber" className="ml-1.5" title="Open role not re-checked in 30+ days">
                        Stale
                      </Badge>
                    )}
                  </TD>
                </TR>
                {isOpen && (
                  <tr id={`opp-${o.id}-details`} className="bg-zinc-50/70 dark:bg-zinc-900/50">
                    <td colSpan={colCount} className="px-4 py-4 sm:px-12">
                      <OpportunityExpandedRow id={o.id} />
                    </td>
                  </tr>
                )}
              </Fragment>
            );
          })}
        </TBody>
      </Table>
    </TableContainer>
  );
}
