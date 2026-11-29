import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "../client";
import { queryKeys } from "../queryKeys";
import type { AuthStatus, LoginRequest } from "../types";

export function useAuthStatus() {
  return useQuery({
    queryKey: queryKeys.auth,
    queryFn: () => apiFetch<AuthStatus>("/auth/status"),
    staleTime: 60_000,
    retry: false,
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: LoginRequest) => apiFetch<void>("/auth/login", { method: "POST", json: body }),
    onSuccess: () => qc.invalidateQueries(),
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<void>("/auth/logout", { method: "POST" }),
    // Flip the cached status immediately so AuthGate redirects to /login without a stale-status bounce.
    onSuccess: () => qc.setQueryData<AuthStatus>(queryKeys.auth, { auth_enabled: true, authenticated: false }),
  });
}
