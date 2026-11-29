import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, toQuery, type QueryParams } from "../client";
import { queryKeys } from "../queryKeys";
import type {
  CompanyDetail,
  ContactDetail,
  ContactFacets,
  ContactSummary,
  ContactUpdate,
  FieldChange,
  Paginated,
} from "../types";

export function useContacts(params: QueryParams, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: queryKeys.contacts(params),
    queryFn: () => apiFetch<Paginated<ContactSummary>>(`/contacts${toQuery(params)}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    enabled: options.enabled ?? true,
  });
}

export function useContactFacets() {
  return useQuery({
    queryKey: queryKeys.contactFacets,
    queryFn: () => apiFetch<ContactFacets>("/contacts/facets"),
    staleTime: 30_000,
  });
}

export function useContact(id: number) {
  return useQuery({
    queryKey: queryKeys.contact(id),
    queryFn: () => apiFetch<ContactDetail>(`/contacts/${id}`),
    staleTime: 30_000,
    enabled: Number.isFinite(id) && id > 0,
  });
}

export function useContactHistory(id: number, page: number) {
  return useQuery({
    queryKey: queryKeys.contactHistory(id, page),
    queryFn: () => apiFetch<Paginated<FieldChange>>(`/contacts/${id}/history${toQuery({ page, page_size: 20 })}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    enabled: Number.isFinite(id) && id > 0,
  });
}

type ListSnapshot = [readonly unknown[], Paginated<ContactSummary> | undefined][];

function patchContact<T extends ContactSummary>(contact: T, patch: ContactUpdate): T {
  const next = { ...contact };
  if (patch.outreach_status !== undefined) next.outreach_status = patch.outreach_status;
  if (patch.next_follow_up_on !== undefined) next.next_follow_up_on = patch.next_follow_up_on;
  if (patch.last_contacted_on !== undefined) next.last_contacted_on = patch.last_contacted_on;
  return next;
}

/** PATCH a contact with an optimistic update of every cached list (People page inline edits). */
export function useUpdateContact() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: ContactUpdate }) =>
      apiFetch<ContactDetail>(`/contacts/${id}`, { method: "PATCH", json: body }),
    onMutate: async ({ id, body }) => {
      await qc.cancelQueries({ queryKey: queryKeys.contactsLists });
      const snapshot: ListSnapshot = qc.getQueriesData<Paginated<ContactSummary>>({ queryKey: queryKeys.contactsLists });
      qc.setQueriesData<Paginated<ContactSummary>>({ queryKey: queryKeys.contactsLists }, (old) =>
        old ? { ...old, items: old.items.map((c) => (c.id === id ? patchContact(c, body) : c)) } : old,
      );
      const detail = qc.getQueryData<ContactDetail>(queryKeys.contact(id));
      if (detail) qc.setQueryData(queryKeys.contact(id), patchContact(detail, body));
      return { snapshot, detail };
    },
    onError: (_err, { id }, context) => {
      context?.snapshot.forEach(([key, data]) => qc.setQueryData(key, data));
      if (context?.detail) qc.setQueryData(queryKeys.contact(id), context.detail);
    },
    onSuccess: (data) => {
      qc.setQueryData(queryKeys.contact(data.id), data);
      // Keep embedded copies on the company detail page in sync.
      qc.setQueryData<CompanyDetail>(queryKeys.company(data.company.id), (old) =>
        old
          ? {
              ...old,
              top_contacts: old.top_contacts.map((c) => (c.id === data.id ? { ...c, ...pickSummary(data) } : c)),
              contacts: old.contacts.map((c) => (c.id === data.id ? { ...c, ...pickSummary(data) } : c)),
            }
          : old,
      );
    },
    onSettled: (_data, _err, { id }) => {
      void qc.invalidateQueries({ queryKey: queryKeys.contactsRoot });
      void qc.invalidateQueries({ queryKey: ["contact", id, "history"] });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}

function pickSummary(d: ContactDetail): Partial<ContactSummary> {
  return {
    outreach_status: d.outreach_status,
    next_follow_up_on: d.next_follow_up_on,
    last_contacted_on: d.last_contacted_on,
    designation: d.designation,
    department: d.department,
    professional_email: d.professional_email,
    email_status: d.email_status,
    linkedin_url: d.linkedin_url,
    recommended_rank: d.recommended_rank,
    outreach_priority: d.outreach_priority,
  };
}

export function useDeleteContact() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/contacts/${id}`, { method: "DELETE" }),
    onSuccess: (_d, id) => {
      qc.removeQueries({ queryKey: queryKeys.contact(id) });
      void qc.invalidateQueries({ queryKey: queryKeys.contactsRoot });
      void qc.invalidateQueries({ queryKey: ["company"] });
      void qc.invalidateQueries({ queryKey: queryKeys.companiesRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}
