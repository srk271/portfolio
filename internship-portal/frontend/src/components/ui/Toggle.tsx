import clsx from "clsx";
import { useId, type ReactNode } from "react";

export interface ToggleProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: ReactNode;
  description?: ReactNode;
  disabled?: boolean;
  className?: string;
}

/** Accessible switch (role="switch") with a visible text label. */
export function Toggle({ checked, onChange, label, description, disabled, className }: ToggleProps) {
  const id = useId();
  return (
    <div className={clsx("flex items-center gap-2.5", className)}>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={clsx(
          "relative inline-flex h-5 w-9 shrink-0 items-center rounded-full transition-colors disabled:opacity-50",
          checked ? "bg-indigo-600 dark:bg-indigo-500" : "bg-zinc-300 dark:bg-zinc-700",
        )}
      >
        <span
          aria-hidden="true"
          className={clsx(
            "inline-block size-4 rounded-full bg-white shadow transition-transform",
            checked ? "translate-x-4.5" : "translate-x-0.5",
          )}
        />
      </button>
      <label htmlFor={id} className="cursor-pointer text-sm text-zinc-700 select-none dark:text-zinc-300">
        {label}
        {description && <span className="block text-xs text-zinc-500 dark:text-zinc-400">{description}</span>}
      </label>
    </div>
  );
}

export interface ChipProps {
  selected: boolean;
  onClick: () => void;
  children: ReactNode;
  count?: number;
}

/** Filter chip; `aria-pressed` conveys the selected state. */
export function Chip({ selected, onClick, children, count }: ChipProps) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={clsx(
        "inline-flex h-8 items-center gap-1.5 rounded-full px-3 text-sm font-medium whitespace-nowrap ring-1 transition-colors ring-inset",
        selected
          ? "bg-indigo-600 text-white ring-indigo-600 hover:bg-indigo-500 dark:bg-indigo-500 dark:ring-indigo-500"
          : "bg-white text-zinc-700 ring-zinc-300 hover:bg-zinc-50 dark:bg-zinc-900 dark:text-zinc-300 dark:ring-zinc-700 dark:hover:bg-zinc-800",
      )}
    >
      {children}
      {count !== undefined && (
        <span
          className={clsx(
            "rounded-full px-1.5 text-xs tabular-nums",
            selected ? "bg-white/20 text-white" : "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-400",
          )}
        >
          {count}
        </span>
      )}
    </button>
  );
}
