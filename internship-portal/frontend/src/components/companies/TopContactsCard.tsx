import { Phone, Trophy } from "lucide-react";
import { Link } from "react-router";
import { useContact } from "@/api/hooks/useContacts";
import type { ContactSummary } from "@/api/types";
import { OutreachStatusSelect } from "@/components/contacts/OutreachStatusSelect";
import { LinkedInLink } from "@/components/common/ExternalLink";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { EmailWithStatus } from "@/components/common/VerificationBadge";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";

function OutreachApproach({ contactId }: { contactId: number }) {
  const detail = useContact(contactId);
  if (detail.isPending) return <Skeleton className="h-3.5 w-3/4" />;
  if (detail.isError) return null;
  const approach = detail.data.outreach_approach;
  if (!approach) return null;
  return (
    <p className="text-sm leading-6 text-zinc-600 dark:text-zinc-400">
      <span className="font-medium text-zinc-800 dark:text-zinc-200">Approach: </span>
      <span className="whitespace-pre-wrap">{approach}</span>
    </p>
  );
}

function TopContact({ contact }: { contact: ContactSummary }) {
  return (
    <li className="space-y-2.5 px-4 py-4 sm:px-5">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex size-7 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-xs font-semibold text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300">
            {contact.recommended_rank ?? "–"}
          </span>
          <div className="min-w-0">
            <Link
              to={`/people/${contact.id}`}
              className="font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400"
            >
              {contact.full_name}
            </Link>
            <p className="text-sm text-zinc-500 dark:text-zinc-400">{contact.designation ?? "Designation unknown"}</p>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <LinkedInLink href={contact.linkedin_url} name={contact.full_name} />
          <ScoreBadge score={contact.relevance_score} explanation={contact.relevance_explanation} label="Relevance" />
        </div>
      </div>
      <div className="flex flex-col gap-3 pl-10 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0 space-y-1">
          <EmailWithStatus email={contact.professional_email} status={contact.email_status} layout="inline" />
          {contact.phone && (
            <p className="flex items-center gap-1 text-xs text-zinc-500 dark:text-zinc-400">
              <Phone className="size-3" aria-hidden="true" />
              {contact.phone}
            </p>
          )}
        </div>
        <OutreachStatusSelect contact={contact} className="sm:w-44" />
      </div>
      <div className="pl-10">
        <OutreachApproach contactId={contact.id} />
      </div>
    </li>
  );
}

export function TopContactsCard({ contacts }: { contacts: ContactSummary[] }) {
  return (
    <Card>
      <CardHeader
        title="Top 3 recommended contacts"
        description="Ranked by relevance, then contactability (verified > public > estimated)"
        icon={<Trophy className="size-4" aria-hidden="true" />}
      />
      {contacts.length === 0 ? (
        <EmptyState
          compact
          title="No recommended contacts yet"
          description="Contacts with relevance 5+ are ranked here after the people research stage runs."
        />
      ) : (
        <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
          {contacts.map((c) => (
            <TopContact key={c.id} contact={c} />
          ))}
        </ul>
      )}
    </Card>
  );
}
