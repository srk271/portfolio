import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { apiFetch, isNotConfiguredError, toQuery, type QueryParams } from "../client";
import { queryKeys } from "../queryKeys";
import type {
  ClassifyResponse,
  CreateResearchJobsResponse,
  Paginated,
  ResearchJobDetail,
  ResearchJobSummary,
} from "../types";
import { isActiveJob } from "@/lib/constants";
import { invalidateAfterJobFinished } from "./invalidate";

/** Rule-based preview (no AI, no cost). Caller passes already-debounced text. */
export function useClassify(text: string) {
  const trimmed = text.trim();
  return useQuery({
    queryKey: queryKeys.classify(text),
    queryFn: ({ signal }) => apiFetch<ClassifyResponse>("/research/classify", { method: "POST", json: { text }, signal }),
    enabled: trimmed.length > 0,
    staleTime: Infinity,
    placeholderData: keepPreviousData,
    retry: false,
  });
}

export function useCreateJobs() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (text: string) =>
      apiFetch<CreateResearchJobsResponse>("/research/jobs", { method: "POST", json: { text } }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
      void qc.invalidateQueries({ queryKey: queryKeys.settings });
    },
    onError: (error) => {
      // A 503 means the key disappeared since Settings was loaded: refresh it so every banner and the sidebar agree.
      if (isNotConfiguredError(error)) {
        void qc.invalidateQueries({ queryKey: queryKeys.settings });
        void qc.invalidateQueries({ queryKey: queryKeys.overview });
      }
    },
  });
}

export function useJobs(params: QueryParams, options: { enabled?: boolean } = {}) {
  return useQuery({
    queryKey: queryKeys.jobs(params),
    queryFn: () => apiFetch<Paginated<ResearchJobSummary>>(`/research/jobs${toQuery(params)}`),
    staleTime: 0,
    placeholderData: keepPreviousData,
    enabled: options.enabled ?? true,
    refetchInterval: (query) => (query.state.data?.items.some((j) => isActiveJob(j.status)) ? 2_000 : false),
  });
}

/** Top-bar indicator: count of queued/running jobs, polled every 5 s. */
export function useActiveJobsCount() {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: queryKeys.activeJobs,
    queryFn: () => apiFetch<Paginated<ResearchJobSummary>>(`/research/jobs${toQuery({ status: ["queued", "running"], page_size: 1 })}`),
    refetchInterval: 5_000,
    retry: false,
  });
  const total = query.data?.total;
  const previous = useRef<number | undefined>(undefined);
  useEffect(() => {
    if (previous.current !== undefined && total !== undefined && total < previous.current) {
      invalidateAfterJobFinished(qc);
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
    }
    previous.current = total;
  }, [total, qc]);
  return query;
}

/** Job detail, polled every 2 s while queued/running. Invalidates lists when it finishes. */
export function useJob(id: number | null, initial?: ResearchJobSummary) {
  const qc = useQueryClient();
  const query = useQuery({
    queryKey: queryKeys.job(id ?? -1),
    queryFn: () => apiFetch<ResearchJobDetail>(`/research/jobs/${id}`),
    enabled: id !== null && id > 0,
    staleTime: 0,
    refetchInterval: (q) => {
      const status = q.state.data?.status ?? initial?.status;
      if (q.state.status === "error") return false;
      return status && isActiveJob(status) ? 2_000 : false;
    },
  });
  const status = query.data?.status;
  const previous = useRef(status);
  useEffect(() => {
    if (previous.current && status && isActiveJob(previous.current) && !isActiveJob(status)) {
      invalidateAfterJobFinished(qc);
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
    }
    previous.current = status;
  }, [status, qc]);
  return query;
}

export function useCancelJob() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<ResearchJobSummary>(`/research/jobs/${id}/cancel`, { method: "POST" }),
    onSuccess: (job) => {
      void qc.invalidateQueries({ queryKey: queryKeys.job(job.id) });
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
    },
  });
}

export function useRetryJob() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<ResearchJobSummary>(`/research/jobs/${id}/retry`, { method: "POST" }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
    },
  });
}
