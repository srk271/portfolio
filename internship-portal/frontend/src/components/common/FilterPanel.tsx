import clsx from "clsx";
import { SlidersHorizontal } from "lucide-react";
import { useId, useState, type ReactNode } from "react";
import { Card } from "@/components/ui/Card";

export interface FilterPanelProps {
  /** Always-visible search box. */
  search: ReactNode;
  /** Filter controls (a grid); collapsed behind a "Filters" button on phones. */
  children: ReactNode;
  /** Toggles / clear button row; collapsed with the filters on phones. */
  footer?: ReactNode;
  /** Optional always-visible row above the search (e.g. domain chips). */
  header?: ReactNode;
  activeCount: number;
}

export function FilterPanel({ search, children, footer, header, activeCount }: FilterPanelProps) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  return (
    <Card>
      <div className="flex flex-col gap-3 p-4 sm:p-5">
        {header}
        <div className="flex gap-2">
          <div className="min-w-0 flex-1">{search}</div>
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
            aria-controls={panelId}
            className={clsx(
              "inline-flex h-9 shrink-0 items-center gap-1.5 rounded-lg px-3 text-sm font-medium ring-1 ring-inset sm:hidden",
              activeCount > 0
                ? "bg-indigo-50 text-indigo-700 ring-indigo-300 dark:bg-indigo-500/10 dark:text-indigo-300 dark:ring-indigo-500/40"
                : "bg-white text-zinc-700 ring-zinc-300 dark:bg-zinc-900 dark:text-zinc-300 dark:ring-zinc-700",
            )}
          >
            <SlidersHorizontal className="size-4" aria-hidden="true" />
            Filters
            {activeCount > 0 && <span className="rounded-full bg-indigo-600 px-1.5 text-xs text-white tabular-nums">{activeCount}</span>}
          </button>
        </div>
        <div id={panelId} className={clsx("space-y-3", open ? "block" : "hidden sm:block")}>
          {children}
          {footer}
        </div>
      </div>
    </Card>
  );
}
