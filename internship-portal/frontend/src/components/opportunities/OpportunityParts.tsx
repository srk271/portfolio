import clsx from "clsx";
import type { ReactNode } from "react";
import { useUpdateOpportunity, useOpportunity } from "@/api/hooks/useOpportunities";
import { APPLICATION_STATUS_LABELS } from "@/api/labels";
import type { ApplicationStatus, OpportunityDetail, OpportunitySummary } from "@/api/types";
import { ACCESSIBILITY_LABELS, ROLE_FAMILY_LABELS } from "@/lib/constants";
import { ErrorBanner } from "@/components/common/Banners";
import { errorMessage } from "@/lib/errors";
import { TagList, TextBlock } from "@/components/common/Display";
import { Select, optionsFrom } from "@/components/ui/Select";
import { SkeletonText } from "@/components/ui/Skeleton";

const APP_OPTIONS = optionsFrom(APPLICATION_STATUS_LABELS);

export function ApplicationStatusSelect({ opportunity, className }: { opportunity: Pick<OpportunitySummary, "id" | "title" | "application_status">; className?: string }) {
  const update = useUpdateOpportunity();
  return (
    <div className={clsx("min-w-36", className)}>
      <Select
        size="sm"
        aria-label={`Application status for ${opportunity.title}`}
        options={APP_OPTIONS}
        value={opportunity.application_status}
        onChange={(e) => update.mutate({ id: opportunity.id, body: { application_status: e.target.value as ApplicationStatus } })}
      />
      {update.isError && (
        <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">
          {errorMessage(update.error)}
        </p>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <h4 className="mb-1.5 text-xs font-semibold tracking-wide text-zinc-500 uppercase dark:text-zinc-400">{title}</h4>
      {children}
    </div>
  );
}

/** JD, qualifications, skills and status evidence. */
export function OpportunityDetailBody({ detail, compact = false }: { detail: OpportunityDetail; compact?: boolean }) {
  return (
    <div className={clsx("grid gap-5", compact ? "lg:grid-cols-2" : "")}>
      <Section title="Job description">
        <TextBlock text={detail.description} empty="No job description captured." className={compact ? "line-clamp-[12]" : undefined} />
      </Section>
      <div className="space-y-5">
        <Section title="Qualifications">
          <TextBlock text={detail.qualifications} empty="Not specified." />
          {detail.preferred_education && (
            <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
              <span className="font-medium">Preferred education:</span> {detail.preferred_education}
            </p>
          )}
        </Section>
        <Section title="Required skills">
          <TagList items={detail.required_skills} empty="Not specified" />
        </Section>
        <Section title="Status evidence">
          <TextBlock text={detail.status_evidence} empty="No status evidence recorded." />
        </Section>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          {ROLE_FAMILY_LABELS[detail.role_family]} · {ACCESSIBILITY_LABELS[detail.accessibility]}
          {detail.duration && <> · {detail.duration}</>}
        </p>
      </div>
    </div>
  );
}

/** Lazily loads the detail for an expanded table row. */
export function OpportunityExpandedRow({ id }: { id: number }) {
  const query = useOpportunity(id);
  if (query.isPending) return <SkeletonText lines={4} />;
  if (query.isError) return <ErrorBanner error={query.error} onRetry={() => void query.refetch()} />;
  return <OpportunityDetailBody detail={query.data} compact />;
}
