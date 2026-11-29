import type { MessageKind, OutreachThreadDetail } from "@/api/types";
import { todayISO } from "./format";

/** Mirrors the "Allowed when" rules of API.md §9.4 so forms only offer valid message kinds. */
export function allowedKinds(thread: Pick<OutreachThreadDetail, "messages">): MessageKind[] {
  const kinds = new Set(thread.messages.map((m) => m.kind));
  const allowed: MessageKind[] = [];
  const replied = kinds.has("reply");
  if (!kinds.has("initial")) allowed.push("initial");
  if (kinds.has("initial") && !kinds.has("follow_up_1") && !replied) allowed.push("follow_up_1");
  if (kinds.has("follow_up_1") && !kinds.has("follow_up_2") && !replied) allowed.push("follow_up_2");
  if (kinds.has("initial")) allowed.push("reply");
  allowed.push("note");
  return allowed;
}

/** Date input (YYYY-MM-DD) → ISODateTime at local noon, so the server's APP_TIMEZONE date matches. Today → server "now". */
export function dateToOccurredAt(date: string): string | undefined {
  if (!date || date === todayISO()) return undefined;
  const [y, m, d] = date.split("-").map(Number);
  return new Date(y, m - 1, d, 12, 0, 0).toISOString().replace(/\.\d{3}Z$/, "Z");
}
