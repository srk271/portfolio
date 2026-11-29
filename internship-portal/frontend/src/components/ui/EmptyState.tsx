import clsx from "clsx";
import { Inbox } from "lucide-react";
import type { ReactNode } from "react";

export interface EmptyStateProps {
  title: ReactNode;
  description?: ReactNode;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
  compact?: boolean;
}

export function EmptyState({ title, description, icon, action, className, compact = false }: EmptyStateProps) {
  return (
    <div
      role="status"
      className={clsx("flex flex-col items-center justify-center text-center", compact ? "px-4 py-8" : "px-6 py-14", className)}
    >
      <div className="mb-3 flex size-11 items-center justify-center rounded-full bg-zinc-100 text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
        {icon ?? <Inbox className="size-5" aria-hidden="true" />}
      </div>
      <p className="max-w-md text-sm font-medium text-zinc-900 dark:text-zinc-100">{title}</p>
      {description && <div className="mt-1 max-w-md text-sm text-zinc-500 dark:text-zinc-400">{description}</div>}
      {action && <div className="mt-4 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  );
}
