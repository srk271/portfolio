import { CalendarClock } from "lucide-react";
import type { ISODate } from "@/api/types";
import { formatDate, parseISODate } from "@/lib/format";
import { Badge, type Tone } from "@/components/ui/Badge";

export interface DeadlineBadgeProps {
  deadline: ISODate | null;
  deadlineText: string | null;
  daysUntil: number | null;
}

function daysFromToday(deadline: ISODate): number | null {
  const date = parseISODate(deadline);
  if (!date) return null;
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((date.getTime() - today.getTime()) / 86_400_000);
}

/** Red ≤ 7 days, amber ≤ 21, gray if passed, `deadline_text` when there is no exact date. */
export function DeadlineBadge({ deadline, deadlineText, daysUntil }: DeadlineBadgeProps) {
  if (!deadline) {
    if (deadlineText) return <span className="text-sm text-zinc-600 italic dark:text-zinc-400">{deadlineText}</span>;
    return <span className="text-zinc-400 dark:text-zinc-500">—</span>;
  }
  const days = daysUntil ?? daysFromToday(deadline);
  let tone: Tone | null = null;
  let suffix = "";
  if (days !== null) {
    if (days < 0) {
      tone = "gray";
      suffix = "passed";
    } else if (days === 0) {
      tone = "red";
      suffix = "today";
    } else if (days <= 7) {
      tone = "red";
      suffix = `${days}d left`;
    } else if (days <= 21) {
      tone = "amber";
      suffix = `${days}d left`;
    }
  }
  if (!tone) {
    return (
      <span className="inline-flex flex-col text-sm whitespace-nowrap text-zinc-700 dark:text-zinc-300">
        {formatDate(deadline)}
        {days !== null && <span className="text-xs text-zinc-500 dark:text-zinc-400">in {days} days</span>}
      </span>
    );
  }
  return (
    <Badge
      tone={tone}
      icon={<CalendarClock className="size-3 shrink-0" aria-hidden="true" />}
      className={days !== null && days < 0 ? "line-through decoration-zinc-400/70" : undefined}
    >
      {formatDate(deadline)} · {suffix}
    </Badge>
  );
}
