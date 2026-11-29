import { Link } from "react-router";
import type { CompanySummary } from "@/api/types";
import { formatNumber, hostnameOf } from "@/lib/format";
import { Muted, RelativeTime } from "@/components/common/Display";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { SortableHeader } from "@/components/common/SortableHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";

export interface CompanyTableProps {
  companies: CompanySummary[];
  sort: string;
  onSort: (sort: string) => void;
}

export function CompanyTable({ companies, sort, onSort }: CompanyTableProps) {
  return (
    <TableContainer>
      <Table>
        <caption className="sr-only">Companies</caption>
        <THead>
          <tr>
            <SortableHeader field="name" sort={sort} onSort={onSort}>
              Name
            </SortableHeader>
            <TH>Industry</TH>
            <TH>HQ</TH>
            <TH>Hiring status</TH>
            <SortableHeader field="priority_score" sort={sort} onSort={onSort} defaultDirection="desc">
              Priority
            </SortableHeader>
            <SortableHeader field="contacts_count" sort={sort} onSort={onSort} defaultDirection="desc">
              Contacts
            </SortableHeader>
            <SortableHeader field="open_opportunities_count" sort={sort} onSort={onSort} defaultDirection="desc">
              Open internships
            </SortableHeader>
            <TH>Depth</TH>
            <SortableHeader field="last_researched_at" sort={sort} onSort={onSort} defaultDirection="desc">
              Last researched
            </SortableHeader>
          </tr>
        </THead>
        <TBody>
          {companies.map((c) => (
            <TR key={c.id}>
              <TD className="min-w-48">
                <Link
                  to={`/companies/${c.id}`}
                  className="font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                >
                  {c.name}
                </Link>
                {c.domain || c.website ? (
                  <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">{c.domain ?? hostnameOf(c.website)}</p>
                ) : null}
              </TD>
              <TD className="min-w-36">{c.industry ?? <Muted />}</TD>
              <TD className="min-w-32">{c.headquarters ?? <Muted />}</TD>
              <TD>
                <StatusBadge type="hiring" value={c.hiring_status} />
              </TD>
              <TD>
                <ScoreBadge score={c.priority_score} explanation={c.priority_explanation} label="Priority" />
              </TD>
              <TD className="tabular-nums">
                {formatNumber(c.contacts_count)}
                {c.verified_emails_count > 0 && (
                  <span className="ml-1 text-xs text-emerald-700 dark:text-emerald-400">({c.verified_emails_count} verified)</span>
                )}
              </TD>
              <TD className="tabular-nums">
                {formatNumber(c.open_opportunities_count)}
                <span className="text-xs text-zinc-500 dark:text-zinc-400"> / {formatNumber(c.opportunities_count)}</span>
              </TD>
              <TD>
                <StatusBadge type="depth" value={c.research_depth} />
              </TD>
              <TD>
                <RelativeTime value={c.last_researched_at} />
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </TableContainer>
  );
}
