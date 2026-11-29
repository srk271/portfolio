import {
  Activity,
  BadgeCheck,
  Briefcase,
  Building2,
  CalendarClock,
  Clock,
  MessageSquare,
  Send,
  Telescope,
  TrendingUp,
  Users,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { useActivity } from "@/api/hooks/useAutomation";
import { useOverview } from "@/api/hooks/useOverview";
import { DOMAIN_GROUP_LABELS, HIRING_STATUS_LABELS, INPUT_TYPE_LABELS } from "@/api/labels";
import type { OverviewResponse } from "@/api/types";
import { ErrorBanner, NotConfiguredBanner } from "@/components/common/Banners";
import { RelativeTime, StatTile } from "@/components/common/Display";
import { QueryView } from "@/components/common/QueryView";
import { ScoreBadge } from "@/components/common/ScoreBadge";
import { StatusBadge } from "@/components/common/StatusBadge";
import { DeadlineBadge } from "@/components/opportunities/DeadlineBadge";
import { ButtonLink } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton, SkeletonText } from "@/components/ui/Skeleton";
import { ACTIVITY_KIND_LABELS, DOMAIN_GROUP_ORDER } from "@/lib/constants";
import { formatCost, formatNumber, pluralize } from "@/lib/format";

const iconCls = "size-4.5";

function OverviewSkeleton() {
  return (
    <div className="space-y-6" role="status" aria-label="Loading overview">
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {Array.from({ length: 8 }, (_, i) => (
          <div key={i} className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
            <Skeleton className="h-3.5 w-24" />
            <Skeleton className="mt-3 h-7 w-16" />
          </div>
        ))}
      </div>
      <div className="grid gap-6 lg:grid-cols-3">
        {Array.from({ length: 3 }, (_, i) => (
          <div key={i} className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <Skeleton className="mb-4 h-4 w-32" />
            <SkeletonText lines={4} />
          </div>
        ))}
      </div>
    </div>
  );
}

function StatGrid({ data }: { data: OverviewResponse }) {
  const t = data.totals;
  const o = data.outreach;
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      <StatTile
        label="Companies"
        value={formatNumber(t.companies)}
        icon={<Building2 className={iconCls} aria-hidden="true" />}
        to="/companies"
        sublabel={`${formatNumber(t.companies_full)} full · ${formatNumber(t.companies_light)} light`}
      />
      <StatTile
        label="Contacts"
        value={formatNumber(t.contacts)}
        icon={<Users className={iconCls} aria-hidden="true" />}
        to="/people"
        sublabel="Relevant professionals found"
      />
      <StatTile
        label="Verified emails"
        value={formatNumber(t.verified_emails)}
        icon={<BadgeCheck className={iconCls} aria-hidden="true" />}
        to="/people?email_status=verified"
        sublabel={`+ ${formatNumber(t.public_emails)} public · ${formatNumber(t.estimated_emails)} estimated`}
      />
      <StatTile
        label="Active internships"
        value={formatNumber(t.active_opportunities)}
        icon={<Briefcase className={iconCls} aria-hidden="true" />}
        to="/internships?status=currently_open"
        sublabel={`${formatNumber(t.opportunities_shortlisted)} shortlisted in total`}
      />
      <StatTile
        label="Emails sent"
        value={formatNumber(o.emails_sent)}
        icon={<Send className={iconCls} aria-hidden="true" />}
        to="/outreach"
      />
      <StatTile
        label="Replies"
        value={formatNumber(o.replies)}
        icon={<MessageSquare className={iconCls} aria-hidden="true" />}
        to="/outreach"
      />
      <StatTile
        label="Follow-ups pending"
        value={formatNumber(o.follow_ups_pending)}
        icon={<CalendarClock className={iconCls} aria-hidden="true" />}
        to="/people?follow_up_due=true"
        tone={o.follow_ups_overdue > 0 ? "danger" : "default"}
        sublabel={
          o.follow_ups_overdue > 0 ? (
            <span className="font-medium text-red-600 dark:text-red-400">{formatNumber(o.follow_ups_overdue)} overdue</span>
          ) : (
            "None overdue"
          )
        }
      />
      <StatTile
        label="Research (7 days)"
        value={formatNumber(data.research.jobs_last_7_days)}
        icon={<Telescope className={iconCls} aria-hidden="true" />}
        to="/automation"
        sublabel={`${
          data.research.cost_last_7_days_usd === null ? "No spend yet" : `${formatCost(data.research.cost_last_7_days_usd)} est.`
        } · ${pluralize(data.research.pending_queue_items, "queued suggestion")}`}
      />
    </div>
  );
}

function DomainTiles({ data }: { data: OverviewResponse }) {
  return (
    <Card aria-labelledby="domains-heading">
      <CardHeader
        id="domains-heading"
        title="Internships by domain"
        description="Shortlisted roles that are not closed"
        icon={<TrendingUp className="size-4" aria-hidden="true" />}
      />
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-b-xl bg-zinc-200 sm:grid-cols-5 dark:bg-zinc-800">
        {DOMAIN_GROUP_ORDER.map((key) => (
          <Link
            key={key}
            to={`/internships?domain_group=${key}`}
            className="group bg-white px-4 py-4 transition-colors last:col-span-2 hover:bg-indigo-50/50 sm:last:col-span-1 dark:bg-zinc-900 dark:hover:bg-indigo-500/5"
          >
            <p className="text-xs font-medium text-zinc-500 group-hover:text-indigo-600 dark:text-zinc-400 dark:group-hover:text-indigo-400">
              {DOMAIN_GROUP_LABELS[key]}
            </p>
            <p className="mt-1 text-xl font-semibold text-zinc-900 tabular-nums dark:text-zinc-50">
              {formatNumber(data.domain_groups[key] ?? 0)}
            </p>
          </Link>
        ))}
      </div>
    </Card>
  );
}

function ListCard({
  title,
  icon,
  viewAll,
  children,
}: {
  title: string;
  icon: ReactNode;
  viewAll?: string;
  children: ReactNode;
}) {
  return (
    <Card className="flex flex-col">
      <CardHeader
        title={title}
        icon={icon}
        actions={
          viewAll && (
            <Link to={viewAll} className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400">
              View all
            </Link>
          )
        }
      />
      <div className="flex-1">{children}</div>
    </Card>
  );
}

function UpcomingDeadlines({ data }: { data: OverviewResponse }) {
  if (data.upcoming_deadlines.length === 0) {
    return <EmptyState compact title="No upcoming deadlines" description="Open or upcoming shortlisted internships with a dated deadline appear here." />;
  }
  return (
    <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
      {data.upcoming_deadlines.map((o) => (
        <li key={o.id} className="flex items-start justify-between gap-3 px-4 py-3 sm:px-5">
          <div className="min-w-0">
            <Link to={`/internships/${o.id}`} className="block truncate text-sm font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400">
              {o.title}
            </Link>
            <Link to={`/companies/${o.company.id}`} className="block truncate text-xs text-zinc-500 hover:underline dark:text-zinc-400">
              {o.company.name}
            </Link>
          </div>
          <DeadlineBadge deadline={o.deadline} deadlineText={o.deadline_text} daysUntil={o.days_until_deadline} />
        </li>
      ))}
    </ul>
  );
}

function TopCompanies({ data }: { data: OverviewResponse }) {
  if (data.top_companies.length === 0) {
    return <EmptyState compact title="No companies yet" description="Companies appear here after you run research." />;
  }
  return (
    <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
      {data.top_companies.map((c) => (
        <li key={c.id} className="flex items-center justify-between gap-3 px-4 py-3 sm:px-5">
          <div className="min-w-0">
            <Link to={`/companies/${c.id}`} className="block truncate text-sm font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400">
              {c.name}
            </Link>
            <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">{HIRING_STATUS_LABELS[c.hiring_status]}</p>
          </div>
          <ScoreBadge score={c.priority_score} explanation={c.priority_explanation} label="Priority" />
        </li>
      ))}
    </ul>
  );
}

function RecentJobs({ data }: { data: OverviewResponse }) {
  if (data.recent_jobs.length === 0) {
    return <EmptyState compact title="No research jobs yet." />;
  }
  return (
    <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
      {data.recent_jobs.map((j) => (
        <li key={j.id} className="flex items-start justify-between gap-3 px-4 py-3 sm:px-5">
          <div className="min-w-0">
            <Link to={`/research/jobs/${j.id}`} className="block truncate text-sm font-medium text-zinc-900 hover:text-indigo-600 dark:text-zinc-100 dark:hover:text-indigo-400">
              {j.input_text}
            </Link>
            <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">
              {INPUT_TYPE_LABELS[j.input_type]} · <RelativeTime value={j.created_at} />
            </p>
          </div>
          <StatusBadge type="job" value={j.status} />
        </li>
      ))}
    </ul>
  );
}

function RecentActivity() {
  const query = useActivity({ page_size: 6 });
  return (
    <QueryView query={query} loading={<div className="p-5"><SkeletonText lines={4} /></div>} errorClassName="m-4">
      {(data) =>
        data.items.length === 0 ? (
          <EmptyState compact title="No activity yet." />
        ) : (
          <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
            {data.items.map((a) => (
              <li key={a.id} className="px-4 py-3 sm:px-5">
                <p className="line-clamp-2 text-sm text-zinc-800 dark:text-zinc-200">{a.message}</p>
                <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
                  {ACTIVITY_KIND_LABELS[a.kind]} · <RelativeTime value={a.created_at} />
                </p>
              </li>
            ))}
          </ul>
        )
      }
    </QueryView>
  );
}

export default function OverviewPage() {
  const query = useOverview();

  if (query.isPending) return <OverviewSkeleton />;
  if (query.isError && !query.data) {
    return (
      <div className="space-y-6">
        <ErrorBanner error={query.error} onRetry={() => void query.refetch()} retrying={query.isFetching} />
        <EmptyState
          title="Overview unavailable"
          description="Totals, deadlines and recent research load from the backend API. Start the server and press Retry."
        />
      </div>
    );
  }
  const data = query.data;
  const isEmpty = data.totals.companies === 0 && data.recent_jobs.length === 0;

  return (
    <div className="space-y-6">
      {!data.anthropic_configured && <NotConfiguredBanner />}

      {isEmpty && (
        <Card>
          <EmptyState
            icon={<Telescope className="size-5" aria-hidden="true" />}
            title="No research yet. Paste a company name, LinkedIn URL or job link in the Research Workspace to get started."
            action={
              <ButtonLink to="/research" variant="primary" icon={<Telescope className="size-4" aria-hidden="true" />}>
                Open Research Workspace
              </ButtonLink>
            }
          />
        </Card>
      )}

      {(data.research.jobs_running > 0 || data.research.jobs_queued > 0) && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-sky-200 bg-sky-50 px-4 py-2.5 text-sm text-sky-900 dark:border-sky-500/30 dark:bg-sky-500/10 dark:text-sky-100">
          <Clock className="size-4" aria-hidden="true" />
          <span>
            {formatNumber(data.research.jobs_running)} running · {formatNumber(data.research.jobs_queued)} queued
          </span>
          <Link to="/research" className="ml-auto font-medium underline-offset-2 hover:underline">
            View progress
          </Link>
        </div>
      )}

      <StatGrid data={data} />
      <DomainTiles data={data} />

      <div className="grid gap-6 lg:grid-cols-2">
        <ListCard title="Upcoming deadlines" icon={<CalendarClock className="size-4" aria-hidden="true" />} viewAll="/internships?sort=deadline">
          <UpcomingDeadlines data={data} />
        </ListCard>
        <ListCard title="Top companies" icon={<Building2 className="size-4" aria-hidden="true" />} viewAll="/companies">
          <TopCompanies data={data} />
        </ListCard>
        <ListCard title="Recent research" icon={<Telescope className="size-4" aria-hidden="true" />} viewAll="/research">
          <RecentJobs data={data} />
        </ListCard>
        <ListCard title="Recent activity" icon={<Activity className="size-4" aria-hidden="true" />} viewAll="/automation">
          <RecentActivity />
        </ListCard>
      </div>

      {data.research.last_job_finished_at && (
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          <Clock className="mr-1 inline size-3.5 align-[-2px]" aria-hidden="true" />
          Last research finished <RelativeTime value={data.research.last_job_finished_at} />. Counts refresh automatically while jobs run.
        </p>
      )}
    </div>
  );
}
