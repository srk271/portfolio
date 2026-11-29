import clsx from "clsx";
import { CircleCheck, TriangleAlert } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useContact, useContacts } from "@/api/hooks/useContacts";
import { useCreateThreadWithMessage } from "@/api/hooks/useOutreach";
import { RELATIONSHIP_LABELS } from "@/api/labels";
import type { ContactSummary, MessageKind, OutreachThreadDetail, RelationshipStatus } from "@/api/types";
import { formatDate, todayISO } from "@/lib/format";
import { dateToOccurredAt } from "@/lib/outreach";
import { ErrorBanner } from "@/components/common/Banners";
import { SearchInput } from "@/components/common/SearchInput";
import { VerificationBadge } from "@/components/common/VerificationBadge";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Dialog";
import { Field, Input, Textarea } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";
import { SkeletonText } from "@/components/ui/Skeleton";

type FirstMessage = "initial" | "note" | "none";

const FIRST_MESSAGE_OPTIONS: { value: FirstMessage; label: string }[] = [
  { value: "initial", label: "I sent the initial email" },
  { value: "note", label: "Just a note (planning)" },
  { value: "none", label: "Nothing yet (create the thread only)" },
];

function ContactPicker({ onPick }: { onPick: (c: ContactSummary) => void }) {
  const [q, setQ] = useState("");
  const contacts = useContacts({ q, page_size: 8, sort: "-relevance_score" });
  return (
    <div className="space-y-3">
      <SearchInput label="Search contacts" placeholder="Search by name, company or email" value={q} onChange={setQ} debounceMs={250} />
      {contacts.isPending ? (
        <SkeletonText lines={4} />
      ) : contacts.isError ? (
        <ErrorBanner error={contacts.error} onRetry={() => void contacts.refetch()} />
      ) : contacts.data.items.length === 0 ? (
        <p className="py-6 text-center text-sm text-zinc-500 dark:text-zinc-400">
          {q ? "No contacts match this search." : "No contacts yet. Contacts are discovered when a company is researched."}
        </p>
      ) : (
        <ul className="divide-y divide-zinc-100 rounded-lg border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {contacts.data.items.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => onPick(c)}
                className="flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left hover:bg-zinc-50 dark:hover:bg-zinc-800/50"
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-zinc-900 dark:text-zinc-100">{c.full_name}</span>
                  <span className="block truncate text-xs text-zinc-500 dark:text-zinc-400">
                    {c.designation ?? "—"} · {c.company.name}
                  </span>
                </span>
                <VerificationBadge status={c.email_status} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

interface Props {
  open: boolean;
  onClose: () => void;
  initialContactId?: number | null;
  onCreated: (thread: OutreachThreadDetail) => void;
}

export function LogOutreachForm({ open, onClose, initialContactId = null, onCreated }: Props) {
  const preset = useContact(initialContactId ?? -1);
  const [picked, setPicked] = useState<ContactSummary | null>(null);
  const contact: ContactSummary | null = picked ?? (initialContactId ? (preset.data ?? null) : null);
  const [email, setEmail] = useState<string | null>(null);
  const [subject, setSubject] = useState("");
  const [relationship, setRelationship] = useState<RelationshipStatus>("cold");
  const [first, setFirst] = useState<FirstMessage>("initial");
  const [date, setDate] = useState(todayISO());
  const [body, setBody] = useState("");
  const [created, setCreated] = useState<OutreachThreadDetail | null>(null);
  const create = useCreateThreadWithMessage();

  const emailValue = email ?? contact?.professional_email ?? "";
  const blocked = contact?.outreach_status === "do_not_contact";

  const reset = () => {
    setPicked(null);
    setEmail(null);
    setSubject("");
    setRelationship("cold");
    setFirst("initial");
    setDate(todayISO());
    setBody("");
    setCreated(null);
    create.reset();
  };
  const close = () => {
    reset();
    onClose();
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!contact || blocked) return;
    create.mutate(
      {
        thread: {
          contact_id: contact.id,
          email_address: emailValue.trim() || null,
          subject: subject.trim() || null,
          relationship_status: relationship,
        },
        message:
          first === "none"
            ? null
            : { kind: first as MessageKind, subject: subject.trim() || null, body: body.trim() || null, occurred_at: dateToOccurredAt(date) },
      },
      {
        onSuccess: (thread) => {
          setCreated(thread);
          onCreated(thread);
        },
      },
    );
  };

  return (
    <Drawer
      open={open}
      onClose={close}
      title="Log outreach"
      description="Record an email you sent yourself. The app computes the next follow-up date."
      footer={
        created ? (
          <Button variant="primary" onClick={close}>
            Done
          </Button>
        ) : (
          <>
            <Button onClick={close}>Cancel</Button>
            <Button variant="primary" type="submit" form="log-outreach-form" loading={create.isPending} disabled={!contact || blocked}>
              Save
            </Button>
          </>
        )
      }
    >
      <div className="px-5 py-5">
        {created ? (
          <div className="space-y-3 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-100">
            <p className="flex items-center gap-2 font-semibold">
              <CircleCheck className="size-4" aria-hidden="true" /> Outreach logged for {created.contact.full_name}
            </p>
            <p>
              Next action: <span className="font-medium">{created.next_action ?? "None"}</span>
              {created.next_action_due_on && <> — due {formatDate(created.next_action_due_on)}</>}
            </p>
          </div>
        ) : (
          <form id="log-outreach-form" onSubmit={submit} className="space-y-4">
            {create.isError && <ErrorBanner error={create.error} title="Couldn't log outreach" />}
            {!contact ? (
              initialContactId && preset.isPending ? (
                <SkeletonText lines={3} />
              ) : (
                <>
                  <p className="text-sm font-medium text-zinc-800 dark:text-zinc-200">1. Pick a contact</p>
                  <ContactPicker onPick={setPicked} />
                </>
              )
            ) : (
              <>
                <div className="flex items-center justify-between gap-3 rounded-lg bg-zinc-50 px-3 py-2.5 dark:bg-zinc-800/50">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-zinc-900 dark:text-zinc-100">{contact.full_name}</p>
                    <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">
                      {contact.designation ?? "—"} · {contact.company.name}
                    </p>
                  </div>
                  <Button size="xs" variant="ghost" onClick={() => setPicked(null)} disabled={!!initialContactId && !picked}>
                    Change
                  </Button>
                </div>
                {blocked && (
                  <p className="flex items-center gap-2 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800 dark:bg-red-500/10 dark:text-red-200" role="alert">
                    <TriangleAlert className="size-4" aria-hidden="true" /> This contact is marked “Do not contact”.
                  </p>
                )}
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Email address" hint={contact.email_status === "estimated" ? "This address is an estimate — double-check before sending." : undefined}>
                    {({ id, describedBy }) => (
                      <Input id={id} aria-describedby={describedBy} type="email" value={emailValue} onChange={(e) => setEmail(e.target.value)} />
                    )}
                  </Field>
                  <Field label="Relationship">
                    {({ id }) => (
                      <Select id={id} options={optionsFrom(RELATIONSHIP_LABELS)} value={relationship} onChange={(e) => setRelationship(e.target.value as RelationshipStatus)} />
                    )}
                  </Field>
                </div>
                <Field label="Subject">{({ id }) => <Input id={id} value={subject} onChange={(e) => setSubject(e.target.value)} />}</Field>
                <fieldset className="space-y-2">
                  <legend className="text-xs font-medium text-zinc-600 dark:text-zinc-400">What happened?</legend>
                  {FIRST_MESSAGE_OPTIONS.map((o) => (
                    <label
                      key={o.value}
                      className={clsx(
                        "flex cursor-pointer items-center gap-2 rounded-lg px-3 py-2 text-sm ring-1 ring-inset",
                        first === o.value
                          ? "bg-indigo-50 text-indigo-900 ring-indigo-300 dark:bg-indigo-500/10 dark:text-indigo-100 dark:ring-indigo-500/40"
                          : "ring-zinc-200 dark:ring-zinc-800",
                      )}
                    >
                      <input type="radio" name="first-message" value={o.value} checked={first === o.value} onChange={() => setFirst(o.value)} className="accent-indigo-600" />
                      {o.label}
                    </label>
                  ))}
                </fieldset>
                {first !== "none" && (
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label="Date">{({ id }) => <Input id={id} type="date" max={todayISO()} value={date} onChange={(e) => setDate(e.target.value)} />}</Field>
                    <Field label={first === "note" ? "Note" : "Body or summary (optional)"} className="sm:col-span-2">
                      {({ id }) => <Textarea id={id} rows={4} value={body} onChange={(e) => setBody(e.target.value)} />}
                    </Field>
                  </div>
                )}
              </>
            )}
          </form>
        )}
      </div>
    </Drawer>
  );
}
