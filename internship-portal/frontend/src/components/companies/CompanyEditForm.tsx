import { Lock, LockOpen } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { useUpdateCompany } from "@/api/hooks/useCompanies";
import { HIRING_STATUS_LABELS } from "@/api/labels";
import type { CompanyDetail, CompanyUpdate, HiringStatus } from "@/api/types";
import { ErrorBanner } from "@/components/common/Banners";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Dialog";
import { Field, Input, Textarea } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";

interface FormState {
  name: string;
  website: string;
  industry: string;
  headquarters: string;
  hiring_status: HiringStatus;
  careers_url: string;
  priority_score: string;
  outreach_strategy: string;
  research_notes: string;
  notes: string;
}

function initialState(c: CompanyDetail): FormState {
  return {
    name: c.name,
    website: c.website ?? "",
    industry: c.industry ?? "",
    headquarters: c.headquarters ?? "",
    hiring_status: c.hiring_status,
    careers_url: c.careers_url ?? "",
    priority_score: c.priority_score === null ? "" : String(c.priority_score),
    outreach_strategy: c.outreach_strategy ?? "",
    research_notes: c.research_notes ?? "",
    notes: c.notes ?? "",
  };
}

const nullable = (v: string) => (v.trim() === "" ? null : v.trim());

/** Only changed keys are sent (PATCH semantics). Research-written fields become locked. */
function diff(company: CompanyDetail, s: FormState): CompanyUpdate {
  const body: CompanyUpdate = {};
  if (s.name.trim() && s.name.trim() !== company.name) body.name = s.name.trim();
  if (nullable(s.website) !== company.website) body.website = nullable(s.website);
  if (nullable(s.industry) !== company.industry) body.industry = nullable(s.industry);
  if (nullable(s.headquarters) !== company.headquarters) body.headquarters = nullable(s.headquarters);
  if (s.hiring_status !== company.hiring_status) body.hiring_status = s.hiring_status;
  if (nullable(s.careers_url) !== company.careers_url) body.careers_url = nullable(s.careers_url);
  const score = s.priority_score === "" ? null : Number(s.priority_score);
  if (score !== company.priority_score) body.priority_score = score;
  if (nullable(s.outreach_strategy) !== company.outreach_strategy) body.outreach_strategy = nullable(s.outreach_strategy);
  if (nullable(s.research_notes) !== company.research_notes) body.research_notes = nullable(s.research_notes);
  if (nullable(s.notes) !== company.notes) body.notes = nullable(s.notes);
  return body;
}

function LockedLabel({ text, field, locked, onUnlock, unlocking }: { text: string; field: string; locked: boolean; onUnlock: (f: string) => void; unlocking: boolean }) {
  if (!locked) return <>{text}</>;
  return (
    <span className="inline-flex items-center gap-1.5">
      {text}
      <Lock className="size-3 text-amber-600 dark:text-amber-400" aria-label="Locked: research will not overwrite" />
      <button
        type="button"
        onClick={() => onUnlock(field)}
        disabled={unlocking}
        className="inline-flex items-center gap-0.5 text-[11px] font-medium text-indigo-600 hover:underline disabled:opacity-50 dark:text-indigo-400"
      >
        <LockOpen className="size-3" aria-hidden="true" />
        Unlock
      </button>
    </span>
  );
}

export function CompanyEditForm({ company, open, onClose }: { company: CompanyDetail; open: boolean; onClose: () => void }) {
  const [state, setState] = useState<FormState>(() => initialState(company));
  const update = useUpdateCompany(company.id);
  const unlock = useUpdateCompany(company.id);
  const locked = new Set(company.locked_fields);
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setState((s) => ({ ...s, [key]: value }));
  const label = (text: string, field: string): ReactNode => (
    <LockedLabel text={text} field={field} locked={locked.has(field)} onUnlock={(f) => unlock.mutate({ unlock_fields: [f] })} unlocking={unlock.isPending} />
  );

  const changes = diff(company, state);
  const hasChanges = Object.keys(changes).length > 0;

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!hasChanges) return onClose();
    update.mutate(changes, { onSuccess: onClose });
  };

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={`Edit ${company.name}`}
      description="Fields you edit are locked so future research won't overwrite them. My notes are never touched by research."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" form="company-edit-form" loading={update.isPending} disabled={!hasChanges}>
            Save changes
          </Button>
        </>
      }
    >
      <form id="company-edit-form" onSubmit={submit} className="space-y-4 px-5 py-5">
        {(update.isError || unlock.isError) && <ErrorBanner error={update.error ?? unlock.error} />}
        <Field label={label("Name", "name")}>
          {({ id }) => <Input id={id} value={state.name} onChange={(e) => set("name", e.target.value)} required data-autofocus />}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={label("Website", "website")}>
            {({ id }) => <Input id={id} type="url" inputMode="url" placeholder="https://" value={state.website} onChange={(e) => set("website", e.target.value)} />}
          </Field>
          <Field label={label("Careers page", "careers_url")}>
            {({ id }) => <Input id={id} type="url" inputMode="url" placeholder="https://" value={state.careers_url} onChange={(e) => set("careers_url", e.target.value)} />}
          </Field>
          <Field label={label("Industry", "industry")}>
            {({ id }) => <Input id={id} value={state.industry} onChange={(e) => set("industry", e.target.value)} />}
          </Field>
          <Field label={label("Headquarters", "headquarters")}>
            {({ id }) => <Input id={id} placeholder="City, Country" value={state.headquarters} onChange={(e) => set("headquarters", e.target.value)} />}
          </Field>
          <Field label={label("Hiring status", "hiring_status")}>
            {({ id }) => (
              <Select id={id} options={optionsFrom(HIRING_STATUS_LABELS)} value={state.hiring_status} onChange={(e) => set("hiring_status", e.target.value as HiringStatus)} />
            )}
          </Field>
          <Field label={label("Priority score (0–10)", "priority_score")} hint="Leave empty to unlock and let the app recompute it.">
            {({ id, describedBy }) => (
              <Input
                id={id}
                aria-describedby={describedBy}
                type="number"
                min={0}
                max={10}
                step={1}
                value={state.priority_score}
                onChange={(e) => set("priority_score", e.target.value)}
              />
            )}
          </Field>
        </div>
        <Field label={label("Outreach strategy", "outreach_strategy")}>
          {({ id }) => <Textarea id={id} rows={4} value={state.outreach_strategy} onChange={(e) => set("outreach_strategy", e.target.value)} />}
        </Field>
        <Field label={label("Research notes", "research_notes")}>
          {({ id }) => <Textarea id={id} rows={4} value={state.research_notes} onChange={(e) => set("research_notes", e.target.value)} />}
        </Field>
        <Field label="My notes" hint="Private notes. Research never writes this field.">
          {({ id, describedBy }) => <Textarea id={id} aria-describedby={describedBy} rows={4} value={state.notes} onChange={(e) => set("notes", e.target.value)} />}
        </Field>
      </form>
    </Drawer>
  );
}
