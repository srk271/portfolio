import { Link } from "react-router";
import type { OutreachThreadSummary } from "@/api/types";
import { formatDate } from "@/lib/format";
import { Muted } from "@/components/common/Display";
import { ExternalLink } from "@/components/common/ExternalLink";
import { SortableHeader } from "@/components/common/SortableHeader";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";

function DateCell({ value }: { value: string | null }) {
  return <TD className="whitespace-nowrap tabular-nums">{value ? formatDate(value) : <Muted />}</TD>;
}

/** Tracker table with the Excel "Email Outreach Tracker" columns (DATABASE.md §6.4). */
export function ThreadTable({
  threads,
  sort,
  onSort,
  onOpen,
}: {
  threads: OutreachThreadSummary[];
  sort: string;
  onSort: (sort: string) => void;
  onOpen: (id: number) => void;
}) {
  return (
    <TableContainer>
      <Table>
        <caption className="sr-only">Email outreach tracker</caption>
        <THead>
          <tr>
            <SortableHeader field="contact_name" sort={sort} onSort={onSort}>
              Contact name
            </SortableHeader>
            <SortableHeader field="company_name" sort={sort} onSort={onSort}>
              Company
            </SortableHeader>
            <TH>Designation</TH>
            <TH>Email address</TH>
            <TH>Email subject</TH>
            <SortableHeader field="initial_sent_on" sort={sort} onSort={onSort} defaultDirection="desc">
              Initial email
            </SortableHeader>
            <TH>Email status</TH>
            <TH>Follow-ups</TH>
            <TH>1st follow-up</TH>
            <TH>2nd follow-up</TH>
            <TH>Last reply</TH>
            <SortableHeader field="next_action_due_on" sort={sort} onSort={onSort}>
              Next action
            </SortableHeader>
            <TH>Relationship</TH>
          </tr>
        </THead>
        <TBody>
          {threads.map((t) => (
            <TR key={t.id}>
              <TD className="min-w-40">
                <button
                  type="button"
                  onClick={() => onOpen(t.id)}
                  className="text-left font-medium text-zinc-900 hover:text-indigo-600 hover:underline dark:text-zinc-100 dark:hover:text-indigo-400"
                >
                  {t.contact.full_name}
                </button>
              </TD>
              <TD className="min-w-36">
                <Link to={`/companies/${t.contact.company.id}`} className="hover:text-indigo-600 hover:underline dark:hover:text-indigo-400">
                  {t.contact.company.name}
                </Link>
              </TD>
              <TD className="min-w-36">{t.contact.designation ?? <Muted />}</TD>
              <TD className="max-w-56">
                {t.email_address ? (
                  <ExternalLink href={`mailto:${t.email_address}`} showIcon={false}>
                    {t.email_address}
                  </ExternalLink>
                ) : (
                  <Muted />
                )}
              </TD>
              <TD className="max-w-64 min-w-44">
                <span className="line-clamp-2">{t.subject ?? <Muted>(no subject)</Muted>}</span>
              </TD>
              <DateCell value={t.initial_sent_on} />
              <TD>
                <StatusBadge type="email" value={t.email_status} />
              </TD>
              <TD className="text-center tabular-nums">{t.follow_up_count}</TD>
              <DateCell value={t.first_follow_up_on} />
              <DateCell value={t.second_follow_up_on} />
              <DateCell value={t.last_reply_on} />
              <TD className="min-w-48">
                {t.next_action ? (
                  <>
                    <p className="line-clamp-2 text-sm">{t.next_action}</p>
                    {t.next_action_due_on && <p className="text-xs text-zinc-500 dark:text-zinc-400">due {formatDate(t.next_action_due_on)}</p>}
                  </>
                ) : (
                  <Muted />
                )}
              </TD>
              <TD>
                <StatusBadge type="relationship" value={t.relationship_status} />
              </TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </TableContainer>
  );
}
