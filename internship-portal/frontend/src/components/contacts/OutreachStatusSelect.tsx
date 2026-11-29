import clsx from "clsx";
import { useState } from "react";
import { useUpdateContact } from "@/api/hooks/useContacts";
import { OUTREACH_STATUS_LABELS } from "@/api/labels";
import type { ContactSummary, OutreachStatus } from "@/api/types";
import { errorMessage } from "@/lib/errors";
import { controlClasses } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";

const OPTIONS = optionsFrom(OUTREACH_STATUS_LABELS);

/** Inline outreach status editor → PATCH /contacts/{id} with optimistic update. */
export function OutreachStatusSelect({ contact, className }: { contact: Pick<ContactSummary, "id" | "full_name" | "outreach_status">; className?: string }) {
  const update = useUpdateContact();
  return (
    <div className={clsx("min-w-40", className)}>
      <Select
        size="sm"
        aria-label={`Outreach status for ${contact.full_name}`}
        options={OPTIONS}
        value={contact.outreach_status}
        onChange={(e) => update.mutate({ id: contact.id, body: { outreach_status: e.target.value as OutreachStatus } })}
      />
      {update.isError && (
        <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">
          {errorMessage(update.error)}
        </p>
      )}
    </div>
  );
}

/** Inline next-follow-up date editor → PATCH. Commits on change (or clears with the × in the native picker). */
export function FollowUpDateInput({ contact }: { contact: Pick<ContactSummary, "id" | "full_name" | "next_follow_up_on"> }) {
  const update = useUpdateContact();
  const [draft, setDraft] = useState<string | null>(null);
  const value = draft ?? contact.next_follow_up_on ?? "";
  const commit = (next: string) => {
    setDraft(null);
    const normalized = next || null;
    if (normalized === contact.next_follow_up_on) return;
    update.mutate({ id: contact.id, body: { next_follow_up_on: normalized } });
  };
  return (
    <div className="min-w-36">
      <input
        type="date"
        aria-label={`Next follow-up for ${contact.full_name}`}
        value={value}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={(e) => commit(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") commit((e.target as HTMLInputElement).value);
        }}
        className={clsx(controlClasses, "h-8 px-2 text-xs")}
      />
      {update.isError && (
        <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">
          {errorMessage(update.error)}
        </p>
      )}
    </div>
  );
}
