import type { QueryClient } from "@tanstack/react-query";
import { queryKeys } from "../queryKeys";

/** API.md §13: when a polled job turns terminal, refresh the record lists. */
export function invalidateAfterJobFinished(qc: QueryClient): void {
  void qc.invalidateQueries({ queryKey: queryKeys.companiesRoot });
  void qc.invalidateQueries({ queryKey: queryKeys.contactsRoot });
  void qc.invalidateQueries({ queryKey: queryKeys.opportunitiesRoot });
  void qc.invalidateQueries({ queryKey: queryKeys.overview });
  void qc.invalidateQueries({ queryKey: queryKeys.queueRoot });
  void qc.invalidateQueries({ queryKey: queryKeys.activityRoot });
  void qc.invalidateQueries({ queryKey: ["company"] });
}
