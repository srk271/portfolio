import { Star } from "lucide-react";
import { Link } from "react-router";
import type { ContactSummary } from "@/api/types";
import { Muted } from "@/components/common/Display";
import { LinkedInLink } from "@/components/common/ExternalLink";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { SortableHeader } from "@/components/common/SortableHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmailWithStatus } from "@/components/common/VerificationBadge";
import { Badge } from "@/components/ui/Badge";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";
import { FollowUpDateInput, OutreachStatusSelect } from "./OutreachStatusSelect";

export interface ContactTableProps {
  contacts: ContactSummary[];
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

export function ContactTable({ contacts, sort, onSort, showCompany = true }: ContactTableProps) {
  return (
    <TableContainer>
      <Table>
        <caption className="sr-only">Contacts</caption>
        <THead>
          <tr>
            <Header field="full_name" label="Name" sort={sort} onSort={onSort} />
            {showCompany && <Header field="company_name" label="Company" sort={sort} onSort={onSort} />}
            <Header field="designation" label="Designation / department" sort={sort} onSort={onSort} />
            <TH>
              <span className="sr-only">LinkedIn</span>
              <span aria-hidden="true">in</span>
            </TH>
            <TH>Email</TH>
            <Header field="relevance_score" label="Relevance" sort={sort} onSort={onSort} desc />
            <TH>Priority</TH>
            <Header field="outreach_status" label="Outreach status" sort={sort} onSort={onSort} />
            <Header field="next_follow_up_on" label="Next follow-up" sort={sort} onSort={onSort} />
          </tr>
        </THead>
        <TBody>
          {contacts.map((c) => (
            <TR key={c.id}>
              <TD className="min-w-44">
                <Link
                  to={`/people/${c.id}`}
                  className="font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
                >
                  {c.full_name}
                </Link>
                {c.location && <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">{c.location}</p>}
                {c.is_submitted_input && (
                  <Badge tone="violet" className="mt-1">
                    You submitted
                  </Badge>
                )}
              </TD>
              {showCompany && (
                <TD className="min-w-36">
                  <Link to={`/companies/${c.company.id}`} className="hover:text-indigo-600 hover:underline dark:hover:text-indigo-400">
                    {c.company.name}
                  </Link>
                </TD>
              )}
              <TD className="max-w-56 min-w-40">
                {c.designation ?? <Muted />}
                {c.department && <p className="text-xs text-zinc-500 dark:text-zinc-400">{c.department}</p>}
              </TD>
              <TD className="px-1">
                <LinkedInLink href={c.linkedin_url} name={c.full_name} />
              </TD>
              <TD className="max-w-64 min-w-48">
                <EmailWithStatus email={c.professional_email} status={c.email_status} />
              </TD>
              <TD>
                <ScoreBadge score={c.relevance_score} explanation={c.relevance_explanation} label="Relevance" />
              </TD>
              <TD className="whitespace-nowrap">
                <div className="flex flex-col items-start gap-1">
                  <StatusBadge type="priority" value={c.outreach_priority} />
                  {c.recommended_rank !== null && (
                    <Badge tone="indigo" icon={<Star className="size-3" aria-hidden="true" />}>
                      Top {c.recommended_rank}
                    </Badge>
                  )}
                </div>
              </TD>
              <TD>
                <OutreachStatusSelect contact={c} />
              </TD>
              <TD>
                <FollowUpDateInput contact={c} />
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </TableContainer>
  );
}
