import clsx from "clsx";
import type { HTMLAttributes, ReactNode } from "react";

export type Tone = "green" | "lime" | "amber" | "orange" | "red" | "gray" | "blue" | "indigo" | "violet";

export const toneClasses: Record<Tone, string> = {
  green: "bg-emerald-50 text-emerald-800 ring-emerald-600/25 dark:bg-emerald-400/10 dark:text-emerald-300 dark:ring-emerald-400/30",
  lime: "bg-lime-50 text-lime-800 ring-lime-600/30 dark:bg-lime-400/10 dark:text-lime-300 dark:ring-lime-400/30",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/30 dark:bg-amber-400/10 dark:text-amber-300 dark:ring-amber-400/30",
  orange: "bg-orange-50 text-orange-800 ring-orange-600/30 dark:bg-orange-400/10 dark:text-orange-300 dark:ring-orange-400/30",
  red: "bg-red-50 text-red-700 ring-red-600/25 dark:bg-red-400/10 dark:text-red-300 dark:ring-red-400/30",
  gray: "bg-zinc-100 text-zinc-700 ring-zinc-500/20 dark:bg-zinc-400/10 dark:text-zinc-300 dark:ring-zinc-400/25",
  blue: "bg-sky-50 text-sky-800 ring-sky-600/25 dark:bg-sky-400/10 dark:text-sky-300 dark:ring-sky-400/30",
  indigo: "bg-indigo-50 text-indigo-700 ring-indigo-600/25 dark:bg-indigo-400/10 dark:text-indigo-300 dark:ring-indigo-400/30",
  violet: "bg-violet-50 text-violet-700 ring-violet-600/25 dark:bg-violet-400/10 dark:text-violet-300 dark:ring-violet-400/30",
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: Tone;
  icon?: ReactNode;
  size?: "sm" | "md";
  dashed?: boolean;
}

export function Badge({ tone = "gray", icon, size = "sm", dashed = false, className, children, ...rest }: BadgeProps) {
  return (
    <span
      className={clsx(
        "inline-flex max-w-full items-center gap-1 rounded-md font-medium whitespace-nowrap ring-1 ring-inset",
        size === "sm" ? "px-1.5 py-0.5 text-xs" : "px-2 py-1 text-sm",
        dashed && "ring-0 outline-1 outline-dashed -outline-offset-1 outline-current/40",
        toneClasses[tone],
        className,
      )}
      {...rest}
    >
      {icon}
      <span className="truncate">{children}</span>
    </span>
  );
}
