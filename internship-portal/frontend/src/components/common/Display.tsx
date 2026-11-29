import clsx from "clsx";
import { ArrowLeft } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { ISODateTime } from "@/api/types";
import { formatDateTime, relativeTime } from "@/lib/format";

/** Relative time with the absolute datetime as tooltip (ARCHITECTURE.md §5.3). */
export function RelativeTime({ value, className }: { value: ISODateTime | null | undefined; className?: string }) {
  if (!value) return <span className={clsx("text-zinc-400 dark:text-zinc-600", className)}>—</span>;
  return (
    <time dateTime={value} title={formatDateTime(value)} className={clsx("whitespace-nowrap", className)}>
      {relativeTime(value)}
    </time>
  );
}

export function Muted({ children = "—" }: { children?: ReactNode }) {
  return <span className="text-zinc-400 dark:text-zinc-500">{children}</span>;
}

export interface StatTileProps {
  label: string;
  value: ReactNode;
  sublabel?: ReactNode;
  icon?: ReactNode;
  to?: string;
  tone?: "default" | "danger";
}

export function StatTile({ label, value, sublabel, icon, to, tone = "default" }: StatTileProps) {
  const body = (
    <>
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-medium text-zinc-500 dark:text-zinc-400">{label}</p>
        {icon && <span className="text-zinc-400 dark:text-zinc-500">{icon}</span>}
      </div>
      <p
        className={clsx(
          "mt-2 text-2xl font-semibold tracking-tight tabular-nums",
          tone === "danger" ? "text-red-600 dark:text-red-400" : "text-zinc-900 dark:text-zinc-50",
        )}
      >
        {value}
      </p>
      {sublabel && <div className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{sublabel}</div>}
    </>
  );
  const classes =
    "block min-w-0 rounded-xl border border-zinc-200 bg-white p-4 shadow-xs dark:border-zinc-800 dark:bg-zinc-900";
  if (to) {
    return (
      <Link
        to={to}
        className={clsx(classes, "transition-colors hover:border-indigo-300 hover:bg-indigo-50/30 dark:hover:border-indigo-500/50 dark:hover:bg-indigo-500/5")}
      >
        {body}
      </Link>
    );
  }
  return <div className={classes}>{body}</div>;
}

export interface DefinitionItem {
  label: string;
  value: ReactNode;
  wide?: boolean;
}

export function DefinitionList({ items, className }: { items: DefinitionItem[]; className?: string }) {
  return (
    <dl className={clsx("grid grid-cols-1 gap-x-6 gap-y-4 sm:grid-cols-2", className)}>
      {items.map((item) => (
        <div key={item.label} className={clsx("min-w-0", item.wide && "sm:col-span-2")}>
          <dt className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{item.label}</dt>
          <dd className="mt-1 text-sm break-words text-zinc-900 dark:text-zinc-100">{item.value ?? <Muted />}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Web-derived or user text rendered as plain text (never HTML). */
export function TextBlock({ text, empty = "Not available", className }: { text: string | null | undefined; empty?: string; className?: string }) {
  if (!text || !text.trim()) return <p className="text-sm text-zinc-400 italic dark:text-zinc-500">{empty}</p>;
  return <p className={clsx("text-sm leading-6 whitespace-pre-wrap text-zinc-700 dark:text-zinc-300", className)}>{text}</p>;
}

export function TagList({ items, empty = "None recorded" }: { items: string[]; empty?: string }) {
  if (items.length === 0) return <Muted>{empty}</Muted>;
  return (
    <ul className="flex flex-wrap gap-1.5">
      {items.map((item) => (
        <li
          key={item}
          className="rounded-md bg-zinc-100 px-2 py-0.5 text-xs font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300"
        >
          {item}
        </li>
      ))}
    </ul>
  );
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link
      to={to}
      className="inline-flex items-center gap-1 text-sm font-medium text-zinc-500 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100"
    >
      <ArrowLeft className="size-4" aria-hidden="true" />
      {children}
    </Link>
  );
}

export function DetailHeader({
  title,
  eyebrow,
  badges,
  actions,
  subtitle,
}: {
  title: ReactNode;
  eyebrow?: ReactNode;
  badges?: ReactNode;
  actions?: ReactNode;
  subtitle?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
      <div className="min-w-0">
        {eyebrow && <p className="text-xs font-medium text-zinc-500 dark:text-zinc-400">{eyebrow}</p>}
        <h2 className="mt-0.5 text-xl font-semibold tracking-tight break-words text-zinc-900 sm:text-2xl dark:text-zinc-50">
          {title}
        </h2>
        {subtitle && <div className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">{subtitle}</div>}
        {badges && <div className="mt-3 flex flex-wrap items-center gap-2">{badges}</div>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Collapsible({
  title,
  children,
  defaultOpen = false,
  className,
}: {
  title: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}) {
  return (
    <details open={defaultOpen} className={clsx("group rounded-lg border border-zinc-200 dark:border-zinc-800", className)}>
      <summary className="flex list-none items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm font-medium text-zinc-800 hover:bg-zinc-50 dark:text-zinc-200 dark:hover:bg-zinc-800/50 [&::-webkit-details-marker]:hidden">
        {title}
        <span aria-hidden="true" className="text-zinc-400 transition-transform group-open:rotate-90">
          ›
        </span>
      </summary>
      <div className="border-t border-zinc-200 px-3 py-3 dark:border-zinc-800">{children}</div>
    </details>
  );
}
