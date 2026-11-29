import { Ban, CircleAlert, CircleCheck, Clock, Loader2, TriangleAlert } from "lucide-react";
import type { ReactNode } from "react";
import * as L from "@/api/labels";
import type * as T from "@/api/types";
import { QUEUE_STATUS_LABELS, RESULT_ACTION_LABELS } from "@/lib/constants";
import { Badge, type Tone } from "@/components/ui/Badge";

type Spec<V extends string> = Record<V, { tone: Tone; icon?: ReactNode }>;

const icon = "size-3 shrink-0";

const JOB: Spec<T.JobStatus> = {
  queued: { tone: "gray", icon: <Clock className={icon} aria-hidden="true" /> },
  running: { tone: "blue", icon: <Loader2 className={`${icon} animate-spin`} aria-hidden="true" /> },
  succeeded: { tone: "green", icon: <CircleCheck className={icon} aria-hidden="true" /> },
  partial: { tone: "amber", icon: <TriangleAlert className={icon} aria-hidden="true" /> },
  failed: { tone: "red", icon: <CircleAlert className={icon} aria-hidden="true" /> },
  cancelled: { tone: "gray", icon: <Ban className={icon} aria-hidden="true" /> },
};
const HIRING: Spec<T.HiringStatus> = {
  actively_hiring_interns: { tone: "green" },
  hiring_other_roles: { tone: "blue" },
  no_relevant_openings: { tone: "gray" },
  unknown: { tone: "gray" },
};
const INDIA: Spec<T.IndiaPresence> = {
  india_office: { tone: "indigo" },
  india_remote_or_covering: { tone: "blue" },
  none_found: { tone: "gray" },
  unknown: { tone: "gray" },
};
const DEPTH: Spec<T.ResearchDepth> = { full: { tone: "indigo" }, light: { tone: "violet" } };
const OPPORTUNITY: Spec<T.OpportunityStatus> = {
  currently_open: { tone: "green" },
  not_yet_open: { tone: "blue" },
  unverified: { tone: "amber" },
  networking_only: { tone: "violet" },
  closed: { tone: "gray" },
};
const APPLICATION: Spec<T.ApplicationStatus> = {
  not_applied: { tone: "gray" },
  saved: { tone: "blue" },
  applied: { tone: "indigo" },
  interviewing: { tone: "violet" },
  offer: { tone: "green" },
  rejected: { tone: "red" },
  withdrawn: { tone: "gray" },
};
const OUTREACH: Spec<T.OutreachStatus> = {
  not_contacted: { tone: "gray" },
  planned: { tone: "blue" },
  contacted: { tone: "indigo" },
  replied: { tone: "green" },
  meeting_scheduled: { tone: "green" },
  not_interested: { tone: "gray" },
  do_not_contact: { tone: "red" },
};
const PRIORITY: Spec<T.OutreachPriority> = { high: { tone: "indigo" }, medium: { tone: "blue" }, low: { tone: "gray" } };
const EMAIL: Spec<T.EmailStatus> = {
  draft: { tone: "gray" },
  approved: { tone: "blue" },
  sent: { tone: "indigo" },
  replied: { tone: "green" },
  no_response: { tone: "amber" },
  bounced: { tone: "red" },
  declined: { tone: "gray" },
  opted_out: { tone: "red" },
};
const RELATIONSHIP: Spec<T.RelationshipStatus> = {
  cold: { tone: "gray" },
  contacted: { tone: "blue" },
  engaged: { tone: "indigo" },
  warm: { tone: "orange" },
  referral_offered: { tone: "green" },
  closed: { tone: "gray" },
};
const QUEUE: Spec<T.QueueStatus> = {
  pending: { tone: "amber" },
  queued: { tone: "blue" },
  done: { tone: "green" },
  dismissed: { tone: "gray" },
};
const ACTION: Spec<T.ResultAction> = { created: { tone: "green" }, updated: { tone: "blue" }, unchanged: { tone: "gray" } };

export type StatusBadgeProps =
  | { type: "job"; value: T.JobStatus }
  | { type: "hiring"; value: T.HiringStatus }
  | { type: "india"; value: T.IndiaPresence }
  | { type: "depth"; value: T.ResearchDepth }
  | { type: "opportunity"; value: T.OpportunityStatus }
  | { type: "application"; value: T.ApplicationStatus }
  | { type: "outreach"; value: T.OutreachStatus }
  | { type: "priority"; value: T.OutreachPriority }
  | { type: "email"; value: T.EmailStatus }
  | { type: "relationship"; value: T.RelationshipStatus }
  | { type: "queue"; value: T.QueueStatus }
  | { type: "action"; value: T.ResultAction };

function resolve(props: StatusBadgeProps): { label: string; tone: Tone; icon?: ReactNode } {
  switch (props.type) {
    case "job":
      return { label: L.JOB_STATUS_LABELS[props.value], ...JOB[props.value] };
    case "hiring":
      return { label: L.HIRING_STATUS_LABELS[props.value], ...HIRING[props.value] };
    case "india":
      return { label: L.INDIA_PRESENCE_LABELS[props.value], ...INDIA[props.value] };
    case "depth":
      return { label: props.value === "light" ? "Light" : "Full", ...DEPTH[props.value] };
    case "opportunity":
      return { label: L.OPPORTUNITY_STATUS_LABELS[props.value], ...OPPORTUNITY[props.value] };
    case "application":
      return { label: L.APPLICATION_STATUS_LABELS[props.value], ...APPLICATION[props.value] };
    case "outreach":
      return { label: L.OUTREACH_STATUS_LABELS[props.value], ...OUTREACH[props.value] };
    case "priority":
      return { label: L.OUTREACH_PRIORITY_LABELS[props.value], ...PRIORITY[props.value] };
    case "email":
      return { label: L.EMAIL_STATUS_LABELS[props.value], ...EMAIL[props.value] };
    case "relationship":
      return { label: L.RELATIONSHIP_LABELS[props.value], ...RELATIONSHIP[props.value] };
    case "queue":
      return { label: QUEUE_STATUS_LABELS[props.value], ...QUEUE[props.value] };
    case "action":
      return { label: RESULT_ACTION_LABELS[props.value], ...ACTION[props.value] };
  }
}

/** One badge for every status-like enum; always colour + text, never colour alone. */
export function StatusBadge(props: StatusBadgeProps & { className?: string; title?: string }) {
  const { label, tone, icon: badgeIcon } = resolve(props);
  const title = props.title ?? (props.type === "depth" ? L.RESEARCH_DEPTH_LABELS[props.value] : undefined);
  return (
    <Badge tone={tone} icon={badgeIcon} className={props.className} title={title}>
      {label}
    </Badge>
  );
}
