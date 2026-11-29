import clsx from "clsx";
import { Check, ChevronDown } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";

export interface MultiSelectOption {
  value: string;
  label: string;
  count?: number;
}

export interface MultiSelectProps {
  label: string;
  options: readonly MultiSelectOption[];
  value: readonly string[];
  onChange: (value: string[]) => void;
  className?: string;
  emptyText?: string;
  /** Text shown when nothing is selected (e.g. "All"). */
  allText?: string;
}

/** Popover listbox of checkboxes; keyboard: Enter/Space toggles, Escape closes. */
export function MultiSelect({
  label,
  options,
  value,
  onChange,
  className,
  emptyText = "No options yet",
  allText = "All",
}: MultiSelectProps) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const listId = useId();

  useEffect(() => {
    if (!open) return;
    const onPointer = (e: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const selected = new Set(value);
  const toggle = (v: string) => {
    const next = selected.has(v) ? value.filter((x) => x !== v) : [...value, v];
    onChange(next);
  };

  const summary =
    value.length === 0
      ? allText
      : value.length === 1
        ? (options.find((o) => o.value === value[0])?.label ?? value[0])
        : `${value.length} selected`;

  return (
    <div ref={rootRef} className={clsx("relative min-w-0", className)}>
      <button
        ref={buttonRef}
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen((o) => !o)}
        className={clsx(
          "flex h-9 w-full items-center justify-between gap-2 rounded-lg bg-white px-3 text-left text-sm shadow-xs ring-1 ring-zinc-300 ring-inset",
          "hover:bg-zinc-50 dark:bg-zinc-900 dark:ring-zinc-700 dark:hover:bg-zinc-800",
          value.length > 0 && "ring-indigo-400 dark:ring-indigo-500/60",
        )}
      >
        <span className="min-w-0 truncate">
          <span className="text-zinc-500 dark:text-zinc-400">{label}: </span>
          <span className="font-medium text-zinc-900 dark:text-zinc-100">{summary}</span>
        </span>
        <ChevronDown className="size-4 shrink-0 text-zinc-400" aria-hidden="true" />
      </button>
      {open && (
        <div
          id={listId}
          role="listbox"
          aria-multiselectable="true"
          aria-label={label}
          className="absolute left-0 z-30 mt-1 max-h-72 w-full min-w-56 overflow-y-auto rounded-lg bg-white p-1 shadow-lg ring-1 ring-zinc-200 dark:bg-zinc-900 dark:ring-zinc-700"
        >
          {options.length === 0 ? (
            <p className="px-3 py-2 text-sm text-zinc-500 dark:text-zinc-400">{emptyText}</p>
          ) : (
            options.map((o) => {
              const isSelected = selected.has(o.value);
              return (
                <button
                  key={o.value}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  onClick={() => toggle(o.value)}
                  className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm text-zinc-700 hover:bg-zinc-100 focus-visible:bg-zinc-100 dark:text-zinc-200 dark:hover:bg-zinc-800 dark:focus-visible:bg-zinc-800"
                >
                  <span
                    aria-hidden="true"
                    className={clsx(
                      "flex size-4 shrink-0 items-center justify-center rounded border",
                      isSelected
                        ? "border-indigo-600 bg-indigo-600 text-white dark:border-indigo-500 dark:bg-indigo-500"
                        : "border-zinc-300 dark:border-zinc-600",
                    )}
                  >
                    {isSelected && <Check className="size-3" />}
                  </span>
                  <span className="min-w-0 flex-1 truncate">{o.label}</span>
                  {o.count !== undefined && <span className="text-xs text-zinc-400 tabular-nums">{o.count}</span>}
                </button>
              );
            })
          )}
          {value.length > 0 && (
            <button
              type="button"
              onClick={() => onChange([])}
              className="mt-1 w-full rounded-md border-t border-zinc-100 px-2 py-1.5 text-left text-xs font-medium text-indigo-600 hover:bg-zinc-50 dark:border-zinc-800 dark:text-indigo-400 dark:hover:bg-zinc-800"
            >
              Clear selection
            </button>
          )}
        </div>
      )}
    </div>
  );
}
