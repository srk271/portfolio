import clsx from "clsx";
import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import type { ReactNode } from "react";
import { TH } from "@/components/ui/Table";

export interface SortableHeaderProps {
  field: string;
  sort: string;
  onSort: (sort: string) => void;
  children: ReactNode;
  /** Direction applied on first click (numbers/dates usually start descending). */
  defaultDirection?: "asc" | "desc";
  className?: string;
}

/** Column header that toggles `sort` between `field` and `-field` (API.md §1.1). */
export function SortableHeader({ field, sort, onSort, children, defaultDirection = "asc", className }: SortableHeaderProps) {
  const active = sort === field || sort === `-${field}`;
  const descending = sort === `-${field}`;
  const ariaSort = active ? (descending ? "descending" : "ascending") : "none";
  const next = active ? (descending ? field : `-${field}`) : defaultDirection === "desc" ? `-${field}` : field;
  const Icon = active ? (descending ? ArrowDown : ArrowUp) : ChevronsUpDown;
  return (
    <TH aria-sort={ariaSort} className={className}>
      <button
        type="button"
        onClick={() => onSort(next)}
        className={clsx(
          "-mx-1 inline-flex items-center gap-1 rounded px-1 hover:text-zinc-900 dark:hover:text-zinc-100",
          active && "text-zinc-900 dark:text-zinc-100",
        )}
      >
        {children}
        <Icon className={clsx("size-3.5", !active && "opacity-50")} aria-hidden="true" />
      </button>
    </TH>
  );
}
