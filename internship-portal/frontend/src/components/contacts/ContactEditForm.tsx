import { useState, type FormEvent } from "react";
import { useUpdateContact } from "@/api/hooks/useContacts";
import { OUTREACH_STATUS_LABELS, VERIFICATION_LABELS } from "@/api/labels";
import type { ContactDetail, ContactUpdate, OutreachStatus, VerificationStatus } from "@/api/types";
import { ErrorBanner } from "@/components/common/Banners";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Dialog";
import { Field, Input, Textarea } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";

interface FormState {
  designation: string;
  department: string;
  location: string;
  linkedin_url: string;
  professional_email: string;
  email_status: VerificationStatus;
  phone: string;
  outreach_status: OutreachStatus;
  last_contacted_on: string;
  next_follow_up_on: string;
  notes: string;
}

const nullable = (v: string) => (v.trim() === "" ? null : v.trim());

/** User-entered emails may only be Verified or Publicly listed (API.md §8: "estimated" is research-only). */
const USER_EMAIL_STATUSES: VerificationStatus[] = ["verified", "public_unverified"];

export function ContactEditForm({ contact, open, onClose }: { contact: ContactDetail; open: boolean; onClose: () => void }) {
  const update = useUpdateContact();
  const [state, setState] = useState<FormState>({
    designation: contact.designation ?? "",
    department: contact.department ?? "",
    location: contact.location ?? "",
    linkedin_url: contact.linkedin_url ?? "",
    professional_email: contact.professional_email ?? "",
    email_status: contact.email_status,
    phone: contact.phone ?? "",
    outreach_status: contact.outreach_status,
    last_contacted_on: contact.last_contacted_on ?? "",
    next_follow_up_on: contact.next_follow_up_on ?? "",
    notes: contact.notes ?? "",
  });
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setState((s) => ({ ...s, [key]: value }));

  const body: ContactUpdate = {};
  if (nullable(state.designation) !== contact.designation) body.designation = nullable(state.designation);
  if (nullable(state.department) !== contact.department) body.department = nullable(state.department);
  if (nullable(state.location) !== contact.location) body.location = nullable(state.location);
  if (nullable(state.linkedin_url) !== contact.linkedin_url) body.linkedin_url = nullable(state.linkedin_url);
  const emailChanged = nullable(state.professional_email) !== contact.professional_email;
  if (emailChanged || state.email_status !== contact.email_status) {
    body.professional_email = nullable(state.professional_email);
    if (body.professional_email !== null) body.email_status = state.email_status;
  }
  if (nullable(state.phone) !== contact.phone) body.phone = nullable(state.phone);
  if (state.outreach_status !== contact.outreach_status) body.outreach_status = state.outreach_status;
  if (nullable(state.last_contacted_on) !== contact.last_contacted_on) body.last_contacted_on = nullable(state.last_contacted_on);
  if (nullable(state.next_follow_up_on) !== contact.next_follow_up_on) body.next_follow_up_on = nullable(state.next_follow_up_on);
  if (nullable(state.notes) !== contact.notes) body.notes = nullable(state.notes);
  const hasChanges = Object.keys(body).length > 0;

  const emailNeedsStatus =
    nullable(state.professional_email) !== null && (emailChanged || state.email_status !== contact.email_status) && !USER_EMAIL_STATUSES.includes(state.email_status);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!hasChanges) return onClose();
    if (emailNeedsStatus) return;
    update.mutate({ id: contact.id, body }, { onSuccess: onClose });
  };

  const emailStatusOptions = optionsFrom(VERIFICATION_LABELS).map((o) => ({
    ...o,
    disabled: !USER_EMAIL_STATUSES.includes(o.value) && o.value !== contact.email_status,
  }));

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title={`Edit ${contact.full_name}`}
      description="Research-written fields you change are locked so future research won't overwrite them."
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" form="contact-edit-form" loading={update.isPending} disabled={!hasChanges || emailNeedsStatus}>
            Save changes
          </Button>
        </>
      }
    >
      <form id="contact-edit-form" onSubmit={submit} className="space-y-4 px-5 py-5">
        {update.isError && <ErrorBanner error={update.error} />}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Designation">{({ id }) => <Input id={id} value={state.designation} onChange={(e) => set("designation", e.target.value)} data-autofocus />}</Field>
          <Field label="Department">{({ id }) => <Input id={id} value={state.department} onChange={(e) => set("department", e.target.value)} />}</Field>
          <Field label="Location">{({ id }) => <Input id={id} value={state.location} onChange={(e) => set("location", e.target.value)} />}</Field>
          <Field label="Phone (public business number)">{({ id }) => <Input id={id} value={state.phone} onChange={(e) => set("phone", e.target.value)} />}</Field>
          <Field label="LinkedIn URL" hint="Must be a linkedin.com/in/… profile" className="sm:col-span-2">
            {({ id, describedBy }) => (
              <Input id={id} aria-describedby={describedBy} type="url" value={state.linkedin_url} onChange={(e) => set("linkedin_url", e.target.value)} />
            )}
          </Field>
          <Field label="Professional email">
            {({ id }) => <Input id={id} type="email" value={state.professional_email} onChange={(e) => set("professional_email", e.target.value)} />}
          </Field>
          <Field
            label="Email verification"
            error={emailNeedsStatus ? "Choose Verified or Publicly listed for an email you enter. Estimates come only from research." : undefined}
          >
            {({ id, describedBy }) => (
              <Select
                id={id}
                aria-describedby={describedBy}
                options={emailStatusOptions}
                value={state.email_status}
                onChange={(e) => set("email_status", e.target.value as VerificationStatus)}
              />
            )}
          </Field>
          <Field label="Outreach status">
            {({ id }) => (
              <Select id={id} options={optionsFrom(OUTREACH_STATUS_LABELS)} value={state.outreach_status} onChange={(e) => set("outreach_status", e.target.value as OutreachStatus)} />
            )}
          </Field>
          <div />
          <Field label="Last contacted">{({ id }) => <Input id={id} type="date" value={state.last_contacted_on} onChange={(e) => set("last_contacted_on", e.target.value)} />}</Field>
          <Field label="Next follow-up">{({ id }) => <Input id={id} type="date" value={state.next_follow_up_on} onChange={(e) => set("next_follow_up_on", e.target.value)} />}</Field>
        </div>
        <Field label="My notes">{({ id }) => <Textarea id={id} rows={4} value={state.notes} onChange={(e) => set("notes", e.target.value)} />}</Field>
      </form>
    </Drawer>
  );
}
