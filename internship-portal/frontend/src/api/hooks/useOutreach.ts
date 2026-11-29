import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, toQuery, type QueryParams } from "../client";
import { queryKeys } from "../queryKeys";
import type {
  CreateOutreachMessageRequest,
  CreateOutreachThreadRequest,
  OutreachThreadDetail,
  OutreachThreadSummary,
  Paginated,
  UpdateOutreachThreadRequest,
} from "../types";

export function useThreads(params: QueryParams) {
  return useQuery({
    queryKey: queryKeys.threads(params),
    queryFn: () => apiFetch<Paginated<OutreachThreadSummary>>(`/outreach/threads${toQuery(params)}`),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
  });
}

export function useThread(id: number | null) {
  return useQuery({
    queryKey: queryKeys.thread(id ?? -1),
    queryFn: () => apiFetch<OutreachThreadDetail>(`/outreach/threads/${id}`),
    staleTime: 30_000,
    enabled: id !== null && id > 0,
  });
}

function useInvalidateOutreach() {
  const qc = useQueryClient();
  return (thread?: OutreachThreadDetail) => {
    if (thread) qc.setQueryData(queryKeys.thread(thread.id), thread);
    void qc.invalidateQueries({ queryKey: queryKeys.threadsRoot });
    void qc.invalidateQueries({ queryKey: queryKeys.contactsRoot });
    void qc.invalidateQueries({ queryKey: ["contact"] });
    void qc.invalidateQueries({ queryKey: queryKeys.overview });
    void qc.invalidateQueries({ queryKey: queryKeys.activityRoot });
  };
}

export function useCreateThread() {
  const refresh = useInvalidateOutreach();
  return useMutation({
    mutationFn: (body: CreateOutreachThreadRequest) =>
      apiFetch<OutreachThreadDetail>("/outreach/threads", { method: "POST", json: body }),
    onSuccess: (thread) => refresh(thread),
  });
}

export function useUpdateThread(id: number) {
  const refresh = useInvalidateOutreach();
  return useMutation({
    mutationFn: (body: UpdateOutreachThreadRequest) =>
      apiFetch<OutreachThreadDetail>(`/outreach/threads/${id}`, { method: "PATCH", json: body }),
    onSuccess: (thread) => refresh(thread),
  });
}

export function useDeleteThread() {
  const refresh = useInvalidateOutreach();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<void>(`/outreach/threads/${id}`, { method: "DELETE" }),
    onSuccess: (_d, id) => {
      qc.removeQueries({ queryKey: queryKeys.thread(id) });
      refresh();
    },
  });
}

export function useLogMessage(threadId: number) {
  const refresh = useInvalidateOutreach();
  return useMutation({
    mutationFn: (body: CreateOutreachMessageRequest) =>
      apiFetch<OutreachThreadDetail>(`/outreach/threads/${threadId}/messages`, { method: "POST", json: body }),
    onSuccess: (thread) => refresh(thread),
  });
}

/** Create a thread and immediately log its first message (LogOutreachForm). */
export function useCreateThreadWithMessage() {
  const refresh = useInvalidateOutreach();
  return useMutation({
    mutationFn: async ({ thread, message }: { thread: CreateOutreachThreadRequest; message: CreateOutreachMessageRequest | null }) => {
      const created = await apiFetch<OutreachThreadDetail>("/outreach/threads", { method: "POST", json: thread });
      if (!message) return created;
      return apiFetch<OutreachThreadDetail>(`/outreach/threads/${created.id}/messages`, { method: "POST", json: message });
    },
    onSuccess: (thread) => refresh(thread),
    onError: () => refresh(),
  });
}
