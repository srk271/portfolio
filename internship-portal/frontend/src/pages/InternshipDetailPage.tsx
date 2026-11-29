import { EyeOff, FileSearch, FileText, History, NotebookPen, Pencil, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useDeleteOpportunity, useOpportunity, useOpportunityHistory, useUpdateOpportunity } from "@/api/hooks/useOpportunities";
import { DOMAIN_LABELS, OPPORTUNITY_STATUS_LABELS, SEASON_LABELS } from "@/api/labels";
import type { OpportunityDetail, OpportunityStatus } from "@/api/types";
import { formatDate } from "@/lib/format";
import { errorMessage } from "@/lib/errors";
import { BackLink, DefinitionList, DetailHeader, Muted, RelativeTime, TextBlock } from "@/components/common/Display";
import { ExternalLink } from "@/components/common/ExternalLink";
import { HistoryTable } from "@/components/common/HistoryTable";
import { QueryView } from "@/components/common/QueryView";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { SourceList } from "@/components/common/SourceList";
import { StatusBadge } from "@/components/common/StatusBadge";
import { DeadlineBadge } from "@/components/opportunities/DeadlineBadge";
import { ApplicationStatusSelect, OpportunityDetailBody } from "@/components/opportunities/OpportunityParts";
import { Badge } from "@/components/ui/Badge";
import { Button, buttonClasses } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { ConfirmDialog } from "@/components/ui/Dialog";
import { Input, Label, Textarea } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";
import { CardSkeleton } from "@/components/ui/Skeleton";
import { Toggle } from "@/components/ui/Toggle";

function TrackingCard({ opp }: { opp: OpportunityDetail }) {
  const update = useUpdateOpportunity();
  const [editingNotes, setEditingNotes] = useState(false);
  const [notes, setNotes] = useState(opp.notes ?? "");
  const locked = new Set(opp.locked_fields);
  return (
    <Card>
      <CardHeader title="Tracking" icon={<NotebookPen className="size-4" aria-hidden="true" />} />
      <CardBody className="space-y-4">
        <div className="space-y-1.5">
          <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">Application status</p>
          <ApplicationStatusSelect opportunity={opp} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="opp-status">Hiring status {locked.has("status") && <span className="text-amber-600">(locked)</span>}</Label>
          <Select
            id="opp-status"
            size="sm"
            options={optionsFrom(OPPORTUNITY_STATUS_LABELS)}
            value={opp.status}
            onChange={(e) => update.mutate({ id: opp.id, body: { status: e.target.value as OpportunityStatus } })}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="opp-deadline">Deadline {locked.has("deadline") && <span className="text-amber-600">(locked)</span>}</Label>
          <Input
            id="opp-deadline"
            type="date"
            className="h-8 text-xs"
            defaultValue={opp.deadline ?? ""}
            key={opp.deadline ?? "none"}
            onBlur={(e) => {
              const v = e.target.value || null;
              if (v !== opp.deadline) update.mutate({ id: opp.id, body: { deadline: v } });
            }}
          />
        </div>
        <Toggle
          checked={opp.shortlisted}
          onChange={(shortlisted) => update.mutate({ id: opp.id, body: { shortlisted } })}
          label="Shortlisted"
          description="Non-shortlisted roles are hidden from lists and the Excel export"
        />
        {locked.size > 0 && (
          <Button size="xs" variant="ghost" onClick={() => update.mutate({ id: opp.id, body: { unlock_fields: [...locked] } })}>
            Unlock {locked.size} edited {locked.size === 1 ? "field" : "fields"} for research
          </Button>
        )}
        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">My notes</p>
            {!editingNotes && (
              <Button size="xs" variant="ghost" icon={<Pencil className="size-3" aria-hidden="true" />} onClick={() => setEditingNotes(true)}>
                Edit
              </Button>
            )}
          </div>
          {editingNotes ? (
            <form
              className="space-y-2"
              onSubmit={(e) => {
                e.preventDefault();
                update.mutate({ id: opp.id, body: { notes: notes.trim() ? notes : null } }, { onSuccess: () => setEditingNotes(false) });
              }}
            >
              <Textarea aria-label="My notes" rows={4} value={notes} onChange={(e) => setNotes(e.target.value)} autoFocus />
              <div className="flex justify-end gap-2">
                <Button size="sm" onClick={() => setEditingNotes(false)}>
                  Cancel
                </Button>
                <Button size="sm" type="submit" variant="primary" loading={update.isPending}>
                  Save
                </Button>
              </div>
            </form>
          ) : (
            <TextBlock text={opp.notes} empty="No notes yet." />
          )}
        </div>
        {update.isError && <p className="text-xs text-red-600 dark:text-red-400">{errorMessage(update.error)}</p>}
      </CardBody>
    </Card>
  );
}

function InternshipView({ opp }: { opp: OpportunityDetail }) {
  const navigate = useNavigate();
  const del = useDeleteOpportunity();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [historyPage, setHistoryPage] = useState(1);
  const history = useOpportunityHistory(opp.id, historyPage);
  return (
    <>
      <DetailHeader
        eyebrow={
          <>
            <span className="font-mono">{opp.display_id}</span> ·{" "}
            <Link to={`/companies/${opp.company.id}`} className="text-indigo-600 hover:underline dark:text-indigo-400">
              {opp.company.name}
            </Link>
          </>
        }
        title={opp.title}
        subtitle={[DOMAIN_LABELS[opp.domain], opp.location, opp.season !== "unspecified" ? SEASON_LABELS[opp.season] : null].filter(Boolean).join(" · ")}
        badges={
          <>
            <StatusBadge type="opportunity" value={opp.status} />
            <ScoreBadge score={opp.relevance_score} explanation={opp.relevance_explanation} label="Relevance" size="md" />
            <DeadlineBadge deadline={opp.deadline} deadlineText={opp.deadline_text} daysUntil={opp.days_until_deadline} />
            {!opp.shortlisted && (
              <Badge tone="gray" icon={<EyeOff className="size-3" aria-hidden="true" />}>
                Below shortlist threshold
              </Badge>
            )}
            {opp.is_stale && <Badge tone="amber">Stale: not re-checked in 30+ days</Badge>}
          </>
        }
        actions={
          <>
            {opp.application_url && (
              <a href={opp.application_url} target="_blank" rel="noopener noreferrer" className={buttonClasses("primary")}>
                Apply<span className="sr-only"> (opens in a new tab)</span>
              </a>
            )}
            <Button variant="ghost" onClick={() => setConfirmDelete(true)} icon={<Trash2 className="size-4" aria-hidden="true" />} className="text-red-600 dark:text-red-400">
              Delete
            </Button>
          </>
        }
      />

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="min-w-0 space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title="Role details" icon={<FileText className="size-4" aria-hidden="true" />} />
            <CardBody className="space-y-6">
              <DefinitionList
                items={[
                  { label: "Location", value: opp.location },
                  { label: "Duration", value: opp.duration },
                  { label: "Stipend", value: opp.stipend },
                  { label: "Deadline", value: opp.deadline ? formatDate(opp.deadline) : opp.deadline_text },
                  { label: "Application link", value: opp.application_url ? <ExternalLink href={opp.application_url}>Open application page</ExternalLink> : null },
                  { label: "Last checked", value: <RelativeTime value={opp.last_checked_at} /> },
                  { label: "Relevance", value: opp.relevance_explanation ?? <Muted />, wide: true },
                ]}
              />
              <OpportunityDetailBody detail={opp} />
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Field history" icon={<History className="size-4" aria-hidden="true" />} />
            <HistoryTable query={history} page={historyPage} onPageChange={setHistoryPage} />
          </Card>
        </div>
        <div className="min-w-0 space-y-6">
          <TrackingCard opp={opp} />
          <Card>
            <CardHeader title="Sources" icon={<FileSearch className="size-4" aria-hidden="true" />} />
            <CardBody>
              <SourceList sources={opp.sources} />
            </CardBody>
          </Card>
        </div>
      </div>

      <ConfirmDialog
        open={confirmDelete}
        title={`Delete “${opp.title}”?`}
        message="This removes the internship with its sources and history. The company's priority is recomputed."
        confirmLabel="Delete internship"
        destructive
        loading={del.isPending}
        error={del.isError ? errorMessage(del.error) : undefined}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={() => del.mutate(opp.id, { onSuccess: () => navigate("/internships", { replace: true }) })}
      />
    </>
  );
}

export default function InternshipDetailPage() {
  const { id } = useParams();
  const query = useOpportunity(Number(id));
  return (
    <div className="space-y-6">
      <BackLink to="/internships">Internship Tracker</BackLink>
      <QueryView
        query={query}
        loading={
          <div className="grid gap-6 lg:grid-cols-3">
            <CardSkeleton className="lg:col-span-2" />
            <CardSkeleton />
          </div>
        }
      >
        {(opp) => <InternshipView opp={opp} />}
      </QueryView>
    </div>
  );
}
