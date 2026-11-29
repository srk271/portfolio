import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, toQuery, type QueryParams } from "../client";
import { queryKeys } from "../queryKeys";
import type {
  CompanyDetail,
  FieldChange,
  OpportunityDetail,
  OpportunityFacets,
  OpportunitySummary,
  OpportunityUpdate,
  Paginated,
} from "../types";

export function useOpportunities(params: QueryParams) {
  return useQuery({
    queryKey: queryKeys.opportunities(params),
    queryFn: () => apiFetch<Paginated<OpportunitySummary>>(`/opportunities${toQuery(params)}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
  });
}

export function useOpportunityFacets(shortlisted: "true" | "false" | "all") {
  return useQuery({
    queryKey: queryKeys.opportunityFacets(shortlisted),
    queryFn: () => apiFetch<OpportunityFacets>(`/opportunities/facets${toQuery({ shortlisted })}`),
    staleTime: 30_000,
  });
}

export function useOpportunity(id: number, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: queryKeys.opportunity(id),
    queryFn: () => apiFetch<OpportunityDetail>(`/opportunities/${id}`),
    staleTime: 30_000,
    enabled: (options.enabled ?? true) && Number.isFinite(id) && id > 0,
  });
}

export function useOpportunityHistory(id: number, page: number) {
  return useQuery({
    queryKey: queryKeys.opportunityHistory(id, page),
    queryFn: () => apiFetch<Paginated<FieldChange>>(`/opportunities/${id}/history${toQuery({ page, page_size: 20 })}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    enabled: Number.isFinite(id) && id > 0,
  });
}

type ListSnapshot = [readonly unknown[], Paginated<OpportunitySummary> | undefined][];

function patchOpportunity<T extends OpportunitySummary>(opp: T, patch: OpportunityUpdate): T {
  const next = { ...opp };
  if (patch.application_status !== undefined) next.application_status = patch.application_status;
  if (patch.status !== undefined) next.status = patch.status;
  if (patch.shortlisted !== undefined) next.shortlisted = patch.shortlisted;
  if (patch.deadline !== undefined) next.deadline = patch.deadline;
  return next;
}

export function useUpdateOpportunity() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: OpportunityUpdate }) =>
      apiFetch<OpportunityDetail>(`/opportunities/${id}`, { method: "PATCH", json: body }),
    onMutate: async ({ id, body }) => {
      await qc.cancelQueries({ queryKey: queryKeys.opportunitiesLists });
      const snapshot: ListSnapshot = qc.getQueriesData<Paginated<OpportunitySummary>>({
        queryKey: queryKeys.opportunitiesLists,
      });
      qc.setQueriesData<Paginated<OpportunitySummary>>({ queryKey: queryKeys.opportunitiesLists }, (old) =>
        old ? { ...old, items: old.items.map((o) => (o.id === id ? patchOpportunity(o, body) : o)) } : old,
      );
      const detail = qc.getQueryData<OpportunityDetail>(queryKeys.opportunity(id));
      if (detail) qc.setQueryData(queryKeys.opportunity(id), patchOpportunity(detail, body));
      return { snapshot, detail };
    },
    onError: (_err, { id }, context) => {
      context?.snapshot.forEach(([key, data]) => qc.setQueryData(key, data));
      if (context?.detail) qc.setQueryData(queryKeys.opportunity(id), context.detail);
    },
    onSuccess: (data) => {
      qc.setQueryData(queryKeys.opportunity(data.id), data);
      qc.setQueryData<CompanyDetail>(queryKeys.company(data.company.id), (old) =>
        old
          ? {
              ...old,
              opportunities: old.opportunities.map((o) =>
                o.id === data.id
                  ? { ...o, application_status: data.application_status, status: data.status, shortlisted: data.shortlisted }
                  : o,
              ),
            }
          : old,
      );
    },
    onSettled: (_d, _e, { id }) => {
      void qc.invalidateQueries({ queryKey: queryKeys.opportunitiesRoot });
      void qc.invalidateQueries({ queryKey: ["opportunity", id, "history"] });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}

export function useDeleteOpportunity() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/opportunities/${id}`, { method: "DELETE" }),
    onSuccess: (_d, id) => {
      qc.removeQueries({ queryKey: queryKeys.opportunity(id) });
      void qc.invalidateQueries({ queryKey: queryKeys.opportunitiesRoot });
      void qc.invalidateQueries({ queryKey: ["company"] });
      void qc.invalidateQueries({ queryKey: queryKeys.companiesRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}
