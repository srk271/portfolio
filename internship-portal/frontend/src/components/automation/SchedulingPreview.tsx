import { BellRing, CalendarClock, PauseCircle, Wallet } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";

const FEATURES = [
  { icon: CalendarClock, title: "Scheduled re-research", text: "Daily or weekly re-research of selected companies, or all fully researched ones." },
  { icon: PauseCircle, title: "Enable, pause and resume", text: "Per-company schedules you can switch on and off at any time." },
  { icon: Wallet, title: "Budget-aware", text: "Scheduled jobs respect the daily job and cost limits. Optional auto-run of the queue stays off by default." },
  { icon: BellRing, title: "Notifications", text: "In-app alerts for newly opened internships and approaching deadlines." },
];

/** Static Phase 5 preview: no functional controls (API.md §10). */
export function SchedulingPreview() {
  return (
    <Card>
      <CardHeader
        title="Scheduling"
        description="Scheduled re-research (daily/weekly), with enable, pause and resume per company, arrives in Phase 5."
        icon={<CalendarClock className="size-4" aria-hidden="true" />}
        actions={<Badge tone="violet">Coming in Phase 5</Badge>}
      />
      <CardBody>
        <ul className="grid gap-4 sm:grid-cols-2">
          {FEATURES.map((f) => (
            <li key={f.title} className="flex gap-3 opacity-80">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
                <f.icon className="size-4" aria-hidden="true" />
              </span>
              <div>
                <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">{f.title}</p>
                <p className="mt-0.5 text-xs leading-5 text-zinc-500 dark:text-zinc-400">{f.text}</p>
              </div>
            </li>
          ))}
        </ul>
        <p className="mt-4 text-xs text-zinc-500 dark:text-zinc-400">Until then, nothing runs automatically: use “Run now” on queued suggestions or Re-research on a company.</p>
      </CardBody>
    </Card>
  );
}
