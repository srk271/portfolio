import clsx from "clsx";
import { ArrowDownLeft, ArrowUpRight, StickyNote, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { useDeleteThread, useLogMessage, useThread, useUpdateThread } from "@/api/hooks/useOutreach";
import { EMAIL_STATUS_LABELS, MESSAGE_KIND_LABELS, RELATIONSHIP_LABELS } from "@/api/labels";
import type { EmailStatus, MessageKind, OutreachThreadDetail, RelationshipStatus } from "@/api/types";
import { allowedKinds, dateToOccurredAt } from "@/lib/outreach";
import { formatDate, formatDateTime, todayISO } from "@/lib/format";
import { ErrorBanner } from "@/components/common/Banners";
import { errorMessage } from "@/lib/errors";
import { StatusBadge } from "@/components/common/StatusBadge";
import { Button } from "@/components/ui/Button";
import { ConfirmDialog, Drawer } from "@/components/ui/Dialog";
import { Field, Input, Textarea } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";
import { SkeletonText } from "@/components/ui/Skeleton";

function LogMessageForm({ thread }: { thread: OutreachThreadDetail }) {
  const log = useLogMessage(thread.id);
  const kinds = allowedKinds(thread);
  const [kind, setKind] = useState<MessageKind>(kinds[0]);
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [date, setDate] = useState(todayISO());
  const effectiveKind = kinds.includes(kind) ? kind : kinds[0];

  const submit = (e: FormEvent) => {
    e.preventDefault();
    log.mutate(
      { kind: effectiveKind, subject: subject.trim() || null, body: body.trim() || null, occurred_at: dateToOccurredAt(date) },
      {
        onSuccess: () => {
          setSubject("");
          setBody("");
          setDate(todayISO());
        },
      },
    );
  };

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
      <h3 className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">Log a message</h3>
      {thread.messages.some((m) => m.kind === "reply") && (
        <p className="text-xs text-zinc-500 dark:text-zinc-400">A reply was logged; follow-ups stop on reply.</p>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Type">
          {({ id }) => (
            <Select
              id={id}
              options={optionsFrom(MESSAGE_KIND_LABELS, kinds)}
              value={effectiveKind}
              onChange={(e) => setKind(e.target.value as MessageKind)}
            />
          )}
        </Field>
        <Field label="Date">{({ id }) => <Input id={id} type="date" value={date} max={todayISO()} onChange={(e) => setDate(e.target.value)} />}</Field>
      </div>
      <Field label="Subject (optional)">{({ id }) => <Input id={id} value={subject} onChange={(e) => setSubject(e.target.value)} />}</Field>
      <Field label="Body or summary (optional)">{({ id }) => <Textarea id={id} rows={3} value={body} onChange={(e) => setBody(e.target.value)} />}</Field>
      {log.isError && <p className="text-xs font-medium text-red-600 dark:text-red-400">{errorMessage(log.error)}</p>}
      <div className="flex justify-end">
        <Button type="submit" variant="primary" size="sm" loading={log.isPending}>
          Log {MESSAGE_KIND_LABELS[effectiveKind].toLowerCase()}
        </Button>
      </div>
    </form>
  );
}

function ThreadSettings({ thread }: { thread: OutreachThreadDetail }) {
  const update = useUpdateThread(thread.id);
  const [nextAction, setNextAction] = useState(thread.next_action ?? "");
  const [due, setDue] = useState(thread.next_action_due_on ?? "");
  const dirty = (nextAction.trim() || null) !== thread.next_action || (due || null) !== thread.next_action_due_on;
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Email status">
          {({ id }) => (
            <Select
              id={id}
              options={optionsFrom(EMAIL_STATUS_LABELS)}
              value={thread.email_status}
              onChange={(e) => update.mutate({ email_status: e.target.value as EmailStatus })}
            />
          )}
        </Field>
        <Field label="Relationship">
          {({ id }) => (
            <Select
              id={id}
              options={optionsFrom(RELATIONSHIP_LABELS)}
              value={thread.relationship_status}
              onChange={(e) => update.mutate({ relationship_status: e.target.value as RelationshipStatus })}
            />
          )}
        </Field>
        <Field label="Next action">{({ id }) => <Input id={id} value={nextAction} onChange={(e) => setNextAction(e.target.value)} />}</Field>
        <Field label="Due on">{({ id }) => <Input id={id} type="date" value={due} onChange={(e) => setDue(e.target.value)} />}</Field>
      </div>
      {dirty && (
        <div className="flex justify-end">
          <Button size="sm" loading={update.isPending} onClick={() => update.mutate({ next_action: nextAction.trim() || null, next_action_due_on: due || null })}>
            Save next action
          </Button>
        </div>
      )}
      {update.isError && <p className="text-xs font-medium text-red-600 dark:text-red-400">{errorMessage(update.error)}</p>}
    </div>
  );
}

const DIRECTION_ICON = {
  outbound: <ArrowUpRight className="size-3.5" aria-label="Outbound" />,
  inbound: <ArrowDownLeft className="size-3.5" aria-label="Inbound" />,
};

export function ThreadDetail({ threadId, onClose }: { threadId: number | null; onClose: () => void }) {
  const query = useThread(threadId);
  const del = useDeleteThread();
  const [confirm, setConfirm] = useState(false);
  const thread = query.data;

  return (
    <Drawer
      open={threadId !== null}
      onClose={onClose}
      title={thread ? thread.contact.full_name : "Outreach thread"}
      description={thread ? `${thread.contact.designation ?? "Contact"} · ${thread.contact.company.name}` : undefined}
      widthClass="max-w-2xl"
      footer={
        thread && (
          <Button variant="ghost" className="mr-auto text-red-600 dark:text-red-400" icon={<Trash2 className="size-4" aria-hidden="true" />} onClick={() => setConfirm(true)}>
            Delete thread
          </Button>
        )
      }
    >
      <div className="space-y-6 px-5 py-5">
        {query.isPending && <SkeletonText lines={6} />}
        {query.isError && <ErrorBanner error={query.error} onRetry={() => void query.refetch()} />}
        {thread && (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge type="email" value={thread.email_status} />
              <StatusBadge type="relationship" value={thread.relationship_status} />
              <Link to={`/people/${thread.contact.id}`} className="text-sm text-indigo-600 hover:underline dark:text-indigo-400">
                View contact
              </Link>
            </div>
            <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
              {[
                ["Email", thread.email_address ?? "—"],
                ["Subject", thread.subject ?? "—"],
                ["Initial email", thread.initial_sent_on ? formatDate(thread.initial_sent_on) : "—"],
                ["Follow-ups", String(thread.follow_up_count)],
                ["Last reply", thread.last_reply_on ? formatDate(thread.last_reply_on) : "—"],
                ["Next action", thread.next_action ? `${thread.next_action}${thread.next_action_due_on ? ` (due ${formatDate(thread.next_action_due_on)})` : ""}` : "—"],
              ].map(([label, value]) => (
                <div key={label} className="min-w-0">
                  <dt className="text-xs text-zinc-500 dark:text-zinc-400">{label}</dt>
                  <dd className="mt-0.5 break-words text-zinc-900 dark:text-zinc-100">{value}</dd>
                </div>
              ))}
            </dl>

            <section aria-labelledby="comm-history">
              <h3 id="comm-history" className="mb-3 text-sm font-semibold text-zinc-900 dark:text-zinc-100">
                Communication history
              </h3>
              {thread.messages.length === 0 ? (
                <p className="text-sm text-zinc-500 dark:text-zinc-400">No messages logged yet.</p>
              ) : (
                <ol className="space-y-3">
                  {thread.messages.map((m) => (
                    <li
                      key={m.id}
                      className={clsx(
                        "rounded-lg border px-3 py-2.5",
                        m.kind === "note"
                          ? "border-dashed border-zinc-300 dark:border-zinc-700"
                          : m.direction === "inbound"
                            ? "border-emerald-200 bg-emerald-50/50 dark:border-emerald-500/30 dark:bg-emerald-500/5"
                            : "border-zinc-200 dark:border-zinc-800",
                      )}
                    >
                      <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-500 dark:text-zinc-400">
                        {m.kind === "note" ? <StickyNote className="size-3.5" aria-label="Note" /> : DIRECTION_ICON[m.direction]}
                        <span className="font-medium text-zinc-800 dark:text-zinc-200">{MESSAGE_KIND_LABELS[m.kind]}</span>
                        <span>·</span>
                        <time dateTime={m.occurred_at}>{formatDateTime(m.occurred_at)}</time>
                        <span>· {m.status}</span>
                      </div>
                      {m.subject && <p className="mt-1 text-sm font-medium text-zinc-900 dark:text-zinc-100">{m.subject}</p>}
                      {m.body && <p className="mt-1 text-sm whitespace-pre-wrap text-zinc-700 dark:text-zinc-300">{m.body}</p>}
                    </li>
                  ))}
                </ol>
              )}
            </section>

            <LogMessageForm key={thread.messages.length} thread={thread} />
            <ThreadSettings key={`${thread.id}-${thread.updated_at}`} thread={thread} />
          </>
        )}
      </div>
      <ConfirmDialog
        open={confirm}
        title="Delete this outreach thread?"
        message="The thread and its communication history are removed. The contact is kept."
        confirmLabel="Delete thread"
        destructive
        loading={del.isPending}
        error={del.isError ? errorMessage(del.error) : undefined}
        onCancel={() => setConfirm(false)}
        onConfirm={() =>
          threadId !== null &&
          del.mutate(threadId, {
            onSuccess: () => {
              setConfirm(false);
              onClose();
            },
          })
        }
      />
    </Drawer>
  );
}
