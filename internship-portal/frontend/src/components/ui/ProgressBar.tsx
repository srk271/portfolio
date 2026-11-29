import clsx from "clsx";

export interface ProgressBarProps {
  value: number;
  label: string;
  tone?: "indigo" | "green" | "amber" | "red" | "gray";
  animated?: boolean;
  className?: string;
}

const fills: Record<NonNullable<ProgressBarProps["tone"]>, string> = {
  indigo: "bg-indigo-600 dark:bg-indigo-400",
  green: "bg-emerald-500 dark:bg-emerald-400",
  amber: "bg-amber-500 dark:bg-amber-400",
  red: "bg-red-500 dark:bg-red-400",
  gray: "bg-zinc-400 dark:bg-zinc-500",
};

export function ProgressBar({ value, label, tone = "indigo", animated = false, className }: ProgressBarProps) {
  const pct = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
      className={clsx("h-2 w-full overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800", className)}
    >
      <div
        className={clsx("relative h-full rounded-full transition-[width] duration-500 ease-out", fills[tone])}
        style={{ width: `${Math.max(pct, 2)}%` }}
      >
        {animated && <div className="absolute inset-0 animate-pulse bg-white/25" />}
      </div>
    </div>
  );
}
