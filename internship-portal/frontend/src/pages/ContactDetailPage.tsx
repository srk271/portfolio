import { AtSign, FileSearch, History, Lightbulb, Mail, Pencil, Target, Trash2, UserRound } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useContact, useContactHistory, useDeleteContact } from "@/api/hooks/useContacts";
import { ROLE_CATEGORY_LABELS, SENIORITY_LABELS, VERIFICATION_LABELS } from "@/api/labels";
import type { ContactDetail } from "@/api/types";
import { CONFIDENCE_LABELS } from "@/lib/constants";
import { formatDate } from "@/lib/format";
import { ContactEditForm } from "@/components/contacts/ContactEditForm";
import { FollowUpDateInput, OutreachStatusSelect } from "@/components/contacts/OutreachStatusSelect";
import { errorMessage } from "@/lib/errors";
import { BackLink, DefinitionList, DetailHeader, Muted, RelativeTime, TagList, TextBlock } from "@/components/common/Display";
import { ExternalLink, LinkedInIcon } from "@/components/common/ExternalLink";
import { HistoryTable } from "@/components/common/HistoryTable";
import { QueryView } from "@/components/common/QueryView";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { SourceList } from "@/components/common/SourceList";
import { StatusBadge } from "@/components/common/StatusBadge";
import { EmailWithStatus } from "@/components/common/VerificationBadge";
import { Badge } from "@/components/ui/Badge";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { CardSkeleton } from "@/components/ui/Skeleton";

function ContactView({ contact }: { contact: ContactDetail }) {
  const navigate = useNavigate();
  const del = useDeleteContact();
  const [editOpen, setEditOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [historyPage, setHistoryPage] = useState(1);
  const history = useContactHistory(contact.id, historyPage);

  return (
    <>
      <DetailHeader
        eyebrow={
          <>
            <span className="font-mono">{contact.display_id}</span> ·{" "}
            <Link to={`/companies/${contact.company.id}`} className="text-indigo-600 hover:underline dark:text-indigo-400">
              {contact.company.name}
            </Link>
          </>
        }
        title={contact.full_name}
        subtitle={[contact.designation, contact.department, contact.location].filter(Boolean).join(" · ") || undefined}
        badges={
          <>
            <ScoreBadge score={contact.relevance_score} explanation={contact.relevance_explanation} label="Relevance" size="md" />
            <StatusBadge type="priority" value={contact.outreach_priority} title="Outreach priority" />
            {contact.recommended_rank !== null && <Badge tone="indigo">Top {contact.recommended_rank} at company</Badge>}
            <StatusBadge type="outreach" value={contact.outreach_status} />
            {contact.is_submitted_input && <Badge tone="violet">You submitted this person</Badge>}
            {contact.role_current_confidence === "low" && <Badge tone="amber">Current role uncertain</Badge>}
          </>
        }
        actions={
          <>
            {contact.linkedin_url && (
              <a
                href={contact.linkedin_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-white px-3.5 text-sm font-medium text-zinc-800 shadow-sm ring-1 ring-zinc-300 ring-inset hover:bg-zinc-50 dark:bg-zinc-900 dark:text-zinc-100 dark:ring-zinc-700 dark:hover:bg-zinc-800"
              >
                <LinkedInIcon className="size-4 text-[#0A66C2] dark:text-sky-400" />
                LinkedIn
                <span className="sr-only"> (opens in a new tab)</span>
              </a>
            )}
            <Button onClick={() => setEditOpen(true)} icon={<Pencil className="size-4" aria-hidden="true" />}>
              Edit
            </Button>
            <Button variant="ghost" onClick={() => setConfirmDelete(true)} icon={<Trash2 className="size-4" aria-hidden="true" />} className="text-red-600 dark:text-red-400">
              Delete
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title="Profile" icon={<UserRound className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-5">
              <DefinitionList
                items={[
                  { label: "Designation", value: contact.designation },
                  { label: "Department", value: contact.department },
                  { label: "Role category", value: ROLE_CATEGORY_LABELS[contact.role_category] },
                  { label: "Seniority", value: SENIORITY_LABELS[contact.seniority] },
                  { label: "Location", value: contact.location },
                  { label: "Role confidence", value: CONFIDENCE_LABELS[contact.role_current_confidence] },
                  { label: "Background", value: <TextBlock text={contact.background} empty="Not available" />, wide: true },
                  { label: "Previous experience", value: <TagList items={contact.previous_experience} />, wide: true },
                  { label: "Education", value: <TagList items={contact.education} />, wide: true },
                ]}
              />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Why relevant" icon={<Lightbulb className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-4">
              <TextBlock text={contact.why_relevant} empty="Not recorded." />
              {contact.recruitment_relevance && (
                <div>
                  <h3 className="mb-1 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Recruitment relevance</h3>
                  <TextBlock text={contact.recruitment_relevance} />
                </div>
              )}
              {contact.relevance_explanation && (
                <div>
                  <h3 className="mb-1 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Relevance score</h3>
                  <TextBlock text={contact.relevance_explanation} />
                </div>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Outreach approach" icon={<Target className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-4">
              <TextBlock text={contact.outreach_approach} empty="No approach suggested yet." />
              <div>
                <h3 className="mb-1 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Company outreach strategy</h3>
                <TextBlock text={contact.company_outreach_strategy} empty="No company strategy yet." />
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Outreach threads"
              icon={<Mail className="size-4" aria-hidden="true" />}
              actions={
                <ButtonLink to={`/outreach?contact=${contact.id}`} size="sm" variant="subtle">
                  Log outreach
                </ButtonLink>
              }
            />
            {contact.outreach_threads.length === 0 ? (
              <EmptyState compact title="No outreach logged for this contact yet." />
            ) : (
              <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {contact.outreach_threads.map((t) => (
                  <li key={t.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
                    <div className="min-w-0">
                      <Link to={`/outreach?thread=${t.id}`} className="block truncate text-sm font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400">
                        {t.subject || "(no subject)"}
                      </Link>
                      <p className="text-xs text-zinc-500 dark:text-zinc-400">
                        {t.initial_sent_on ? `Sent ${formatDate(t.initial_sent_on)}` : "Not sent yet"}
                        {t.next_action && <> · Next: {t.next_action}</>}
                      </p>
                    </div>
                    <div className="flex gap-1.5">
                      <StatusBadge type="email" value={t.email_status} />
                      <StatusBadge type="relationship" value={t.relationship_status} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="Field history" icon={<History className="size-4" aria-hidden="true" />} />
            <HistoryTable query={history} page={historyPage} onPageChange={setHistoryPage} />
          </Card>
        </div>

        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader title="Contact details" icon={<AtSign className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-4">
              <div>
                <h3 className="mb-1.5 text-xs font-medium text-zinc-500 dark:text-zinc-400">Professional email</h3>
                <EmailWithStatus email={contact.professional_email} status={contact.email_status} sourceUrl={contact.email_source_url} pattern={contact.email_pattern} />
                {contact.email_status !== "estimated" && contact.email_source_url && (
                  <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
                    Seen on <ExternalLink href={contact.email_source_url}>source page</ExternalLink>
                  </p>
                )}
              </div>
              <div>
                <h3 className="mb-1 text-xs font-medium text-zinc-500 dark:text-zinc-400">Phone</h3>
                {contact.phone ? (
                  <p className="text-sm">
                    {contact.phone}{" "}
                    <span className="text-xs text-zinc-500 dark:text-zinc-400">({VERIFICATION_LABELS[contact.phone_status]})</span>
                    {contact.phone_source_url && (
                      <>
                        {" · "}
                        <ExternalLink href={contact.phone_source_url} className="text-xs">
                          source
                        </ExternalLink>
                      </>
                    )}
                  </p>
                ) : (
                  <Muted>Not available</Muted>
                )}
              </div>
              {contact.other_contacts.length > 0 && (
                <div>
                  <h3 className="mb-1 text-xs font-medium text-zinc-500 dark:text-zinc-400">Other</h3>
                  <ul className="space-y-1 text-sm">
                    {contact.other_contacts.map((o) => (
                      <li key={`${o.label}-${o.value}`}>
                        <span className="text-zinc-500 dark:text-zinc-400">{o.label}: </span>
                        {o.url ? <ExternalLink href={o.url}>{o.value}</ExternalLink> : o.value}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Role evidence: <ExternalLink href={contact.source_url}>source</ExternalLink> · last verified{" "}
                <RelativeTime value={contact.last_verified_at} />
              </p>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="My outreach" icon={<Mail className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-4">
              <div className="space-y-1.5">
                <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">Outreach status</p>
                <OutreachStatusSelect contact={contact} />
              </div>
              <div className="space-y-1.5">
                <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">Next follow-up</p>
                <FollowUpDateInput contact={contact} />
              </div>
              <DefinitionList
                className="sm:grid-cols-1"
                items={[
                  { label: "Last contacted", value: contact.last_contacted_on ? formatDate(contact.last_contacted_on) : null },
                  { label: "My notes", value: <TextBlock text={contact.notes} empty="No notes. Use Edit to add some." /> },
                ]}
              />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Sources" icon={<FileSearch className="size-4" aria-hidden="true" />} />
            <CardBody>
              <SourceList sources={contact.sources} />
            </CardBody>
          </Card>
        </div>
      </div>

      {editOpen && <ContactEditForm contact={contact} open={editOpen} onClose={() => setEditOpen(false)} />}
      <ConfirmDialog
        open={confirmDelete}
        title={`Delete ${contact.full_name}?`}
        message="This removes the contact, their sources, history and outreach threads. The company's top-3 and priority are recomputed."
        confirmLabel="Delete contact"
        destructive
        loading={del.isPending}
        error={del.isError ? errorMessage(del.error) : undefined}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => del.mutate(contact.id, { onSuccess: () => navigate("/people", { replace: true }) })}
      />
    </>
  );
}

export default function ContactDetailPage() {
  const { id } = useParams();
  const query = useContact(Number(id));
  return (
    <div className="space-y-6">
      <BackLink to="/people">People</BackLink>
      <QueryView
        query={query}
        loading={
          <div className="grid gap-6 lg:grid-cols-3">
            <CardSkeleton className="lg:col-span-2" />
            <CardSkeleton />
          </div>
        }
      >
        {(contact) => <ContactView contact={contact} />}
      </QueryView>
    </div>
  );
}
