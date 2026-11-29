import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, toQuery, type QueryParams } from "../client";
import { queryKeys } from "../queryKeys";
import type {
  CompanyDetail,
  CompanyFacets,
  CompanySummary,
  CompanyUpdate,
  FieldChange,
  Paginated,
  ResearchJobSummary,
} from "../types";

export function useCompanies(params: QueryParams) {
  return useQuery({
    queryKey: queryKeys.companies(params),
    queryFn: () => apiFetch<Paginated<CompanySummary>>(`/companies${toQuery(params)}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
  });
}

export function useCompanyFacets() {
  return useQuery({
    queryKey: queryKeys.companyFacets,
    queryFn: () => apiFetch<CompanyFacets>("/companies/facets"),
    staleTime: 30_000,
  });
}

export function useCompany(id: number) {
  return useQuery({
    queryKey: queryKeys.company(id),
    queryFn: () => apiFetch<CompanyDetail>(`/companies/${id}`),
    staleTime: 30_000,
    enabled: Number.isFinite(id) && id > 0,
    refetchInterval: (query) => (query.state.data?.active_job ? 5_000 : false),
  });
}

export function useCompanyHistory(id: number, page: number) {
  return useQuery({
    queryKey: queryKeys.companyHistory(id, page),
    queryFn: () => apiFetch<Paginated<FieldChange>>(`/companies/${id}/history${toQuery({ page, page_size: 20 })}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    enabled: Number.isFinite(id) && id > 0,
  });
}

export function useUpdateCompany(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: CompanyUpdate) => apiFetch<CompanyDetail>(`/companies/${id}`, { method: "PATCH", json: body }),
    onSuccess: (data) => {
      qc.setQueryData(queryKeys.company(id), data);
      void qc.invalidateQueries({ queryKey: ["company", id, "history"] });
      void qc.invalidateQueries({ queryKey: queryKeys.companiesRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}

export function useDeleteCompany() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/companies/${id}`, { method: "DELETE" }),
    onSuccess: (_data, id) => {
      qc.removeQueries({ queryKey: queryKeys.company(id) });
      void qc.invalidateQueries({ queryKey: queryKeys.companiesRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.contactsRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.opportunitiesRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}

export function useReResearchCompany(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<ResearchJobSummary>(`/companies/${id}/research`, { method: "POST" }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.company(id) });
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}
