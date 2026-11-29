import {
  Briefcase,
  Building2,
  FileSearch,
  History,
  Lightbulb,
  Megaphone,
  Network,
  NotebookPen,
  Pencil,
  Play,
  RefreshCw,
  Target,
  Telescope,
  Trash2,
  Users,
} from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useRunQueueItem } from "@/api/hooks/useAutomation";
import { useCompany, useCompanyHistory, useDeleteCompany, useReResearchCompany, useUpdateCompany } from "@/api/hooks/useCompanies";
import { useSettings } from "@/api/hooks/useSettings";
import { INPUT_TYPE_LABELS, JOB_STEP_LABELS } from "@/api/labels";
import type { CompanyDetail, NewsItem } from "@/api/types";
import { TRISTATE_LABELS } from "@/lib/constants";
import { formatDate, hostnameOf } from "@/lib/format";
import { CompanyEditForm } from "@/components/companies/CompanyEditForm";
import { TopContactsCard } from "@/components/companies/TopContactsCard";
import { ContactTable } from "@/components/contacts/ContactTable";
import { Banner, ErrorBanner } from "@/components/common/Banners";
import { errorMessage } from "@/lib/errors";
import { BackLink, DefinitionList, DetailHeader, Muted, RelativeTime, TagList, TextBlock } from "@/components/common/Display";
import { ExternalLink } from "@/components/common/ExternalLink";
import { HistoryTable } from "@/components/common/HistoryTable";
import { QueryView } from "@/components/common/QueryView";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { SourceList } from "@/components/common/SourceList";
import { StatusBadge } from "@/components/common/StatusBadge";
import { OpportunityTable } from "@/components/opportunities/OpportunityTable";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { EmptyState } from "@/components/ui/EmptyState";
import { Textarea } from "@/components/ui/Input";
import { ProgressBar } from "@/components/ui/ProgressBar";
import { CardSkeleton } from "@/components/ui/Skeleton";

function NewsList({ items, empty }: { items: NewsItem[]; empty: string }) {
  if (items.length === 0) return <Muted>{empty}</Muted>;
  return (
    <ul className="space-y-2">
      {items.map((n, i) => (
        <li key={`${n.url}-${i}`} className="text-sm">
          <ExternalLink href={n.url} className="font-medium">
            {n.title}
          </ExternalLink>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            {n.date ? formatDate(n.date) : "Undated"} · {hostnameOf(n.url)}
          </p>
        </li>
      ))}
    </ul>
  );
}

function NotesCard({ company }: { company: CompanyDetail }) {
  const update = useUpdateCompany(company.id);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(company.notes ?? "");
  return (
    <Card>
      <CardHeader
        title="Notes"
        icon={<NotebookPen className="size-4" aria-hidden="true" />}
        actions={
          !editing && (
            <Button
              size="xs"
              variant="ghost"
              onClick={() => {
                setDraft(company.notes ?? "");
                setEditing(true);
              }}
              icon={<Pencil className="size-3.5" aria-hidden="true" />}
            >
              Edit my notes
            </Button>
          )
        }
      />
      <CardBody className="space-y-4">
        <div>
          <h3 className="mb-1 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Research notes</h3>
          <TextBlock text={company.research_notes} empty="No research notes." />
        </div>
        <div>
          <h3 className="mb-1 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">My notes</h3>
          {editing ? (
            <form
              className="space-y-2"
              onSubmit={(e) => {
                e.preventDefault();
                update.mutate({ notes: draft.trim() ? draft : null }, { onSuccess: () => setEditing(false) });
              }}
            >
              <Textarea aria-label="My notes" rows={5} value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus />
              {update.isError && <p className="text-xs text-red-600 dark:text-red-400">{errorMessage(update.error)}</p>}
              <div className="flex justify-end gap-2">
                <Button size="sm" onClick={() => setEditing(false)}>
                  Cancel
                </Button>
                <Button size="sm" variant="primary" type="submit" loading={update.isPending}>
                  Save
                </Button>
              </div>
            </form>
          ) : (
            <TextBlock text={company.notes} empty="No notes yet. Research never writes here." />
          )}
        </div>
      </CardBody>
    </Card>
  );
}

function SimilarCompanies({ company, canResearch }: { company: CompanyDetail; canResearch: boolean }) {
  const run = useRunQueueItem();
  return (
    <Card>
      <CardHeader title="Similar companies" description="Discovered during research; saved as light records" icon={<Network className="size-4" aria-hidden="true" />} />
      {company.similar_companies.length === 0 ? (
        <EmptyState compact title="No similar companies recorded." />
      ) : (
        <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
          {company.similar_companies.map((s) => (
            <li key={s.id} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-3 sm:px-5">
              <div className="min-w-0">
                <Link to={`/companies/${s.id}`} className="block text-sm font-medium break-words text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400">
                  {s.name}
                </Link>
                <div className="mt-0.5 flex flex-wrap items-center gap-1.5">
                  <StatusBadge type="depth" value={s.research_depth} />
                  {s.queue_status && <StatusBadge type="queue" value={s.queue_status} />}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <ScoreBadge score={s.priority_score} label="Priority" />
                {s.queue_status === "pending" && s.queue_item_id !== null && (
                  <Button
                    size="xs"
                    variant="subtle"
                    disabled={!canResearch}
                    title={canResearch ? undefined : "Add ANTHROPIC_API_KEY to enable research"}
                    loading={run.isPending && run.variables === s.queue_item_id}
                    onClick={() => run.mutate(s.queue_item_id as number)}
                    icon={<Play className="size-3" aria-hidden="true" />}
                  >
                    Run now
                  </Button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
      {run.isError && <p className="px-5 pb-3 text-xs text-red-600 dark:text-red-400">{errorMessage(run.error)}</p>}
    </Card>
  );
}

function CompanyDetailView({ company }: { company: CompanyDetail }) {
  const navigate = useNavigate();
  const settings = useSettings();
  const canResearch = settings.data?.anthropic.configured !== false;
  const reResearch = useReResearchCompany(company.id);
  const runQueue = useRunQueueItem();
  const del = useDeleteCompany();
  const [editOpen, setEditOpen] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [historyPage, setHistoryPage] = useState(1);
  const history = useCompanyHistory(company.id, historyPage);
  const active = company.active_job;
  const departments = [...new Set([...company.relevant_departments, ...company.finance_divisions])];

  const researchButton = (
    <Button
      variant={company.research_depth === "light" ? "primary" : "secondary"}
      onClick={() => reResearch.mutate()}
      loading={reResearch.isPending}
      disabled={!canResearch || active !== null}
      title={!canResearch ? "Add ANTHROPIC_API_KEY to enable research" : active ? "A research job is already running" : undefined}
      icon={<RefreshCw className="size-4" aria-hidden="true" />}
    >
      {company.research_depth === "light" ? "Run full research" : "Re-research"}
    </Button>
  );

  return (
    <>
      <DetailHeader
        eyebrow={
          <>
            <span className="font-mono">{company.display_id}</span>
            {company.discovered_from && (
              <>
                {" · discovered from "}
                <Link to={`/companies/${company.discovered_from.id}`} className="text-indigo-600 hover:underline dark:text-indigo-400">
                  {company.discovered_from.name}
                </Link>
              </>
            )}
          </>
        }
        title={company.name}
        subtitle={
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            {company.website && <ExternalLink href={company.website}>{hostnameOf(company.website)}</ExternalLink>}
            {company.industry && <span>{company.industry}</span>}
            {company.headquarters && <span>{company.headquarters}</span>}
          </div>
        }
        badges={
          <>
            <ScoreBadge score={company.priority_score} explanation={company.priority_explanation} label="Priority" size="md" />
            <StatusBadge type="hiring" value={company.hiring_status} />
            <StatusBadge type="india" value={company.india_presence} />
            <StatusBadge type="depth" value={company.research_depth} />
            {company.locked_fields.length > 0 && (
              <span className="text-xs text-zinc-500 dark:text-zinc-400">{company.locked_fields.length} locked fields</span>
            )}
          </>
        }
        actions={
          <>
            {researchButton}
            <Button onClick={() => setEditOpen(true)} icon={<Pencil className="size-4" aria-hidden="true" />}>
              Edit
            </Button>
            <Button variant="ghost" onClick={() => setConfirmDelete(true)} icon={<Trash2 className="size-4" aria-hidden="true" />} className="text-red-600 dark:text-red-400">
              Delete
            </Button>
          </>
        }
      />

      {reResearch.isError && <ErrorBanner error={reResearch.error} title="Couldn't start research" />}
      {runQueue.isError && <ErrorBanner error={runQueue.error} title="Couldn't run the queued research" />}

      {active && (
        <Banner
          tone="info"
          icon={<Telescope className="size-5 shrink-0 text-sky-500" aria-hidden="true" />}
          title={`Research in progress: ${JOB_STEP_LABELS[active.current_step]}`}
          actions={
            <Link to={`/research/jobs/${active.id}`} className="text-sm font-medium underline-offset-2 hover:underline">
              View job
            </Link>
          }
        >
          <ProgressBar value={active.progress_percent} label="Research progress" animated={active.status === "running"} className="mt-1 max-w-md" />
          {active.current_message && <p className="text-xs">{active.current_message}</p>}
        </Banner>
      )}

      {company.research_depth === "light" && !active && (
        <Banner
          tone="info"
          title="Light record: discovered as a similar company. People and full profile not researched yet."
          actions={
            <>
              {company.pending_queue_item && company.pending_queue_item.status === "pending" && (
                <Button
                  size="sm"
                  variant="primary"
                  disabled={!canResearch}
                  loading={runQueue.isPending}
                  onClick={() => company.pending_queue_item && runQueue.mutate(company.pending_queue_item.id)}
                  icon={<Play className="size-3.5" aria-hidden="true" />}
                >
                  Run research now
                </Button>
              )}
              <Button size="sm" disabled={!canResearch} loading={reResearch.isPending} onClick={() => reResearch.mutate()} icon={<RefreshCw className="size-3.5" aria-hidden="true" />}>
                Re-research
              </Button>
            </>
          }
        />
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title="Profile" icon={<Building2 className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-5">
              <TextBlock text={company.description} empty="No description captured yet." />
              <DefinitionList
                items={[
                  { label: "Core business", value: company.core_business, wide: true },
                  { label: "Headquarters", value: company.headquarters },
                  { label: "Company size", value: company.company_size },
                  { label: "Office locations", value: <TagList items={company.office_locations} />, wide: true },
                  { label: "Relevant departments & divisions", value: <TagList items={departments} />, wide: true },
                  {
                    label: "Careers page",
                    value: company.careers_url ? <ExternalLink href={company.careers_url}>{hostnameOf(company.careers_url)}</ExternalLink> : null,
                  },
                  {
                    label: "LinkedIn",
                    value: company.linkedin_url ? <ExternalLink href={company.linkedin_url}>Company page</ExternalLink> : null,
                  },
                  { label: "First researched", value: company.first_researched_at ? formatDate(company.first_researched_at) : null },
                  { label: "Last researched", value: <RelativeTime value={company.last_researched_at} /> },
                ]}
              />
            </CardBody>
          </Card>

          <Card>
            <CardHeader
              title="Internships"
              description="All roles found, including ones below the shortlist threshold"
              icon={<Briefcase className="size-4" aria-hidden="true" />}
            />
            <CardBody className="space-y-2 border-b border-zinc-200 dark:border-zinc-800">
              <p className="text-sm text-zinc-700 dark:text-zinc-300">
                <span className="font-medium">Availability: </span>
                {company.internship_availability ?? <Muted>Not determined</Muted>}
              </p>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">
                Runs an internship programme: {TRISTATE_LABELS[company.runs_internship_program]}
              </p>
            </CardBody>
            {company.opportunities.length === 0 ? (
              <EmptyState compact title="No internships tracked for this company yet." />
            ) : (
              <OpportunityTable opportunities={company.opportunities} showCompany={false} />
            )}
          </Card>

          <TopContactsCard contacts={company.top_contacts} />

          <Card>
            <CardHeader title="Outreach strategy" icon={<Target className="size-4" aria-hidden="true" />} />
            <CardBody>
              <TextBlock text={company.outreach_strategy} empty="No outreach strategy yet. It is written by the people research stage." />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title={`All contacts (${company.contacts.length})`} icon={<Users className="size-4" aria-hidden="true" />} />
            {company.contacts.length === 0 ? (
              <EmptyState compact title="No contacts yet. Contacts are discovered when a company is researched." />
            ) : (
              <ContactTable contacts={company.contacts} showCompany={false} />
            )}
          </Card>

          <Card>
            <CardHeader title="Announcements & recruitment updates" icon={<Megaphone className="size-4" aria-hidden="true" />} />
            <CardBody className="grid gap-6 sm:grid-cols-2">
              <div>
                <h3 className="mb-2 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Recent announcements</h3>
                <NewsList items={company.recent_announcements} empty="None recorded" />
              </div>
              <div>
                <h3 className="mb-2 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Recruitment updates</h3>
                <NewsList items={company.recruitment_updates} empty="None recorded" />
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Field history" description="Every change by research or by you" icon={<History className="size-4" aria-hidden="true" />} />
            <HistoryTable query={history} page={historyPage} onPageChange={setHistoryPage} />
          </Card>
        </div>

        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader title="Why this priority?" icon={<Lightbulb className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-4">
              <div className="flex items-center gap-3">
                <ScoreBadge score={company.priority_score} label="Priority" size="md" />
                <span className="text-xs text-zinc-500 dark:text-zinc-400">
                  Domain fit {company.domain_fit_score ?? "—"}/10 · 40% domain fit, 25% internships, 15% India access, 20% contacts
                </span>
              </div>
              <TextBlock text={company.priority_explanation} empty="Not scored yet." />
              {company.domain_fit_explanation && (
                <div>
                  <h3 className="mb-1 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">Domain fit</h3>
                  <TextBlock text={company.domain_fit_explanation} />
                </div>
              )}
            </CardBody>
          </Card>

          <NotesCard company={company} />
          <SimilarCompanies company={company} canResearch={canResearch} />

          <Card>
            <CardHeader title="Research jobs" icon={<Telescope className="size-4" aria-hidden="true" />} />
            {company.recent_jobs.length === 0 ? (
              <EmptyState compact title="No research jobs yet." />
            ) : (
              <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
                {company.recent_jobs.map((j) => (
                  <li key={j.id} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 px-4 py-3 sm:px-5">
                    <div className="min-w-0">
                      <Link to={`/research/jobs/${j.id}`} className="block font-mono text-sm font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400">
                        {j.display_id}
                      </Link>
                      <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">
                        {INPUT_TYPE_LABELS[j.input_type]} · <RelativeTime value={j.created_at} />
                      </p>
                    </div>
                    <StatusBadge type="job" value={j.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <CardHeader title="Sources" description="Grouped by the field they support, with last-verified dates" icon={<FileSearch className="size-4" aria-hidden="true" />} />
            <CardBody>
              <SourceList sources={company.sources} />
            </CardBody>
          </Card>
        </div>
      </div>

      {editOpen && <CompanyEditForm company={company} open={editOpen} onClose={() => setEditOpen(false)} />}
      <ConfirmDialog
        open={confirmDelete}
        title={`Delete ${company.name}?`}
        message="This permanently deletes the company with its contacts, internships, outreach threads and sources. Research jobs keep a label snapshot."
        confirmLabel="Delete company"
        destructive
        loading={del.isPending}
        error={del.isError ? errorMessage(del.error) : undefined}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => del.mutate(company.id, { onSuccess: () => navigate("/companies", { replace: true }) })}
      />
    </>
  );
}

export default function CompanyDetailPage() {
  const { id } = useParams();
  const query = useCompany(Number(id));
  return (
    <div className="space-y-6">
      <BackLink to="/companies">Companies</BackLink>
      <QueryView
        query={query}
        loading={
          <div className="space-y-6">
            <CardSkeleton />
            <div className="grid gap-6 lg:grid-cols-3">
              <CardSkeleton className="lg:col-span-2" />
              <CardSkeleton />
            </div>
          </div>
        }
      >
        {(company) => <CompanyDetailView company={company} />}
      </QueryView>
    </div>
  );
}
