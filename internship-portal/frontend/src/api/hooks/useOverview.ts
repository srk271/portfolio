import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../client";
import { queryKeys } from "../queryKeys";
import type { OverviewResponse } from "../types";

export function useOverview() {
  return useQuery({
    queryKey: queryKeys.overview,
    queryFn: () => apiFetch<OverviewResponse>("/dashboard/overview"),
    staleTime: 10_000,
    refetchInterval: (query) => {
      const data = query.state.data;
      if (!data) return false;
      return data.research.jobs_queued + data.research.jobs_running > 0 ? 10_000 : false;
    },
  });
}
