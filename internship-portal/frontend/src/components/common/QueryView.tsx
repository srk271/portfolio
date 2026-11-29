import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { ErrorBanner } from "./Banners";

export interface QueryViewProps<T> {
  query: UseQueryResult<T>;
  loading: ReactNode;
  children: (data: T) => ReactNode;
  errorClassName?: string;
}

/** Standard loading → error (with Retry) → data rendering for one query. */
export function QueryView<T>({ query, loading, children, errorClassName }: QueryViewProps<T>) {
  if (query.isPending) return <>{loading}</>;
  if (query.isError && query.data === undefined) {
    return (
      <ErrorBanner
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
        className={errorClassName}
      />
    );
  }
  if (query.data === undefined) return <>{loading}</>;
  return <>{children(query.data)}</>;
}
