import { ChevronLeft, ChevronRight } from "lucide-react";
import { formatNumber } from "@/lib/format";
import { Button } from "@/components/ui/Button";

export interface PaginationProps {
  page: number;
  pages: number;
  total: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  noun?: string;
}

export function Pagination({ page, pages, total, pageSize, onPageChange, noun = "results" }: PaginationProps) {
  if (total === 0) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);
  return (
    <nav
      aria-label="Pagination"
      className="flex flex-wrap items-center justify-between gap-3 border-t border-zinc-200 px-4 py-3 text-sm text-zinc-600 sm:px-5 dark:border-zinc-800 dark:text-zinc-400"
    >
      <p>
        <span className="font-medium text-zinc-900 tabular-nums dark:text-zinc-100">
          {formatNumber(from)}–{formatNumber(to)}
        </span>{" "}
        of <span className="font-medium text-zinc-900 tabular-nums dark:text-zinc-100">{formatNumber(total)}</span> {noun}
      </p>
      {pages > 1 && (
        <div className="flex items-center gap-2">
          <Button
            size="sm"
            onClick={() => onPageChange(page - 1)}
            disabled={page <= 1}
            icon={<ChevronLeft className="size-4" aria-hidden="true" />}
          >
            Previous
          </Button>
          <span className="tabular-nums" aria-current="page">
            Page {page} of {pages}
          </span>
          <Button size="sm" onClick={() => onPageChange(page + 1)} disabled={page >= pages}>
            Next
            <ChevronRight className="size-4" aria-hidden="true" />
          </Button>
        </div>
      )}
    </nav>
  );
}
