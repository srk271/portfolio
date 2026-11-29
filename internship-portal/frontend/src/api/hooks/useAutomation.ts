import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, toQuery, type QueryParams } from "../client";
import { queryKeys } from "../queryKeys";
import type { ActivityEntry, Paginated, QueueItem, RunQueueItemResponse } from "../types";

export function useQueue(params: QueryParams) {
  return useQuery({
    queryKey: queryKeys.queue(params),
    queryFn: () => apiFetch<Paginated<QueueItem>>(`/automation/queue${toQuery(params)}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    refetchInterval: (query) =>
      query.state.data?.items.some((i) => i.status === "queued" || i.job_status === "running") ? 5_000 : false,
  });
}

export function useRunQueueItem() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<RunQueueItemResponse>(`/automation/queue/${id}/run`, { method: "POST" }),
    onSuccess: (res) => {
      void qc.invalidateQueries({ queryKey: queryKeys.queueRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.jobsRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.company(res.queue_item.company.id) });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
      void qc.invalidateQueries({ queryKey: queryKeys.activityRoot });
    },
  });
}

export function useDismissQueueItem() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<QueueItem>(`/automation/queue/${id}/dismiss`, { method: "POST" }),
    onSuccess: (item) => {
      void qc.invalidateQueries({ queryKey: queryKeys.queueRoot });
      void qc.invalidateQueries({ queryKey: queryKeys.company(item.company.id) });
      void qc.invalidateQueries({ queryKey: queryKeys.overview });
      void qc.invalidateQueries({ queryKey: queryKeys.activityRoot });
    },
  });
}

export function useActivity(params: QueryParams) {
  return useQuery({
    queryKey: queryKeys.activity(params),
    queryFn: () => apiFetch<Paginated<ActivityEntry>>(`/automation/activity${toQuery(params)}`),
    staleTime: 15_000,
    placeholderData: keepPreviousData,
  });
}
