import { CheckCheck, Inbox, Mail, PenLine, Send, ShieldCheck, Timer, OctagonX } from "lucide-react";
import type { IntegrationStatus } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";

const STEPS = [
  { icon: Mail, title: "Connect your Google account", text: "One-time OAuth consent for Gmail compose, send and read-only access. Tokens are stored encrypted." },
  { icon: PenLine, title: "AI drafts each email", text: "Personalised from the contact's profile, their suggested outreach approach and the company's outreach strategy." },
  { icon: ShieldCheck, title: "You review and approve", text: "Drafts appear in Gmail and here. Nothing is sent without your explicit per-email approval." },
  { icon: Send, title: "The app sends via Gmail", text: "Only approved emails are sent, under a daily send cap. Do-not-contact people are never emailed." },
  { icon: Inbox, title: "Replies are monitored", text: "Inbound replies are logged automatically to the tracker and the contact's outreach status." },
  { icon: Timer, title: "Follow-ups if there is no reply", text: "Follow-up 1 after 5 days, follow-up 2 seven days later. Each one is drafted and needs your approval." },
  { icon: OctagonX, title: "Stops automatically", text: "The sequence stops on reply, decline, opt-out or bounce." },
];

export function GmailConnectPanel({ gmail }: { gmail: IntegrationStatus | undefined }) {
  const connected = gmail?.connected ?? false;
  return (
    <Card>
      <CardHeader
        title="Gmail"
        description={connected ? "Connected" : "Gmail not connected — coming in Phase 4"}
        icon={<Mail className="size-4" aria-hidden="true" />}
        actions={
          <>
            <Badge tone={connected ? "green" : "gray"}>{connected ? "Connected" : `Phase ${gmail?.available_in_phase ?? 4}`}</Badge>
            <Button size="sm" disabled title="Gmail integration arrives in Phase 4">
              Connect Gmail
            </Button>
          </>
        }
      />
      <CardBody className="space-y-5">
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          {gmail?.description ??
            "Gmail is not connected. Phase 4 adds Google OAuth: drafts are created for your approval, nothing is sent without explicit approval, replies are monitored, and follow-ups are scheduled at +5 and +7 days."}
        </p>
        <ol className="grid gap-x-6 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
          {STEPS.map((step, i) => (
            <li key={step.title} className="flex gap-3">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-300">
                <step.icon className="size-4" aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <p className="text-sm font-medium text-zinc-900 dark:text-zinc-100">
                  <span className="text-zinc-400 tabular-nums">{i + 1}.</span> {step.title}
                </p>
                <p className="mt-0.5 text-xs leading-5 text-zinc-500 dark:text-zinc-400">{step.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <div className="rounded-lg border border-dashed border-zinc-300 px-4 py-3 text-xs leading-5 text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
          <p className="mb-1 flex items-center gap-1.5 font-medium text-zinc-800 dark:text-zinc-200">
            <CheckCheck className="size-3.5" aria-hidden="true" /> What Phase 4 will need
          </p>
          A Google Cloud OAuth client (<code className="font-mono">GOOGLE_CLIENT_ID</code>, <code className="font-mono">GOOGLE_CLIENT_SECRET</code>,{" "}
          <code className="font-mono">GOOGLE_REDIRECT_URI</code>) and a <code className="font-mono">TOKEN_ENCRYPTION_KEY</code> in{" "}
          <code className="font-mono">internship-portal/.env</code>. Until then, log the emails you send manually below; the tracker, follow-up dates and Excel
          sheet work the same way.
        </div>
      </CardBody>
    </Card>
  );
}
