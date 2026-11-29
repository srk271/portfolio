import clsx from "clsx";
import { ExternalLink as ExternalLinkIcon } from "lucide-react";
import type { ReactNode } from "react";

export function isSafeUrl(url: string | null | undefined): url is string {
  if (!url) return false;
  return /^(https?:\/\/|mailto:)/i.test(url.trim());
}

export interface ExternalLinkProps {
  href: string | null | undefined;
  children?: ReactNode;
  className?: string;
  showIcon?: boolean;
  title?: string;
  "aria-label"?: string;
}

/** Only renders http(s)/mailto links, always with target=_blank rel=noopener noreferrer. */
export function ExternalLink({ href, children, className, showIcon = true, title, ...rest }: ExternalLinkProps) {
  if (!isSafeUrl(href)) {
    return children ? <span className={className}>{children}</span> : null;
  }
  const isMail = href.toLowerCase().startsWith("mailto:");
  return (
    <a
      href={href}
      target={isMail ? undefined : "_blank"}
      rel="noopener noreferrer"
      title={title ?? (isMail ? undefined : href)}
      aria-label={rest["aria-label"]}
      className={clsx(
        "inline-flex min-w-0 items-center gap-1 text-indigo-600 hover:text-indigo-500 hover:underline dark:text-indigo-400 dark:hover:text-indigo-300",
        className,
      )}
    >
      <span className="truncate">{children ?? href}</span>
      {showIcon && !isMail && <ExternalLinkIcon className="size-3 shrink-0 opacity-70" aria-hidden="true" />}
      {!isMail && <span className="sr-only"> (opens in a new tab)</span>}
    </a>
  );
}

export function LinkedInIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" className={className}>
      <path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.34V9h3.42v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28ZM5.34 7.43a2.07 2.07 0 1 1 0-4.13 2.07 2.07 0 0 1 0 4.13ZM7.12 20.45H3.56V9h3.56v11.45ZM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0Z" />
    </svg>
  );
}

export function LinkedInLink({ href, name }: { href: string | null; name?: string }) {
  if (!isSafeUrl(href)) return <span className="text-zinc-400 dark:text-zinc-600">—</span>;
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      title={href}
      aria-label={name ? `${name} on LinkedIn (opens in a new tab)` : "LinkedIn profile (opens in a new tab)"}
      className="inline-flex size-7 items-center justify-center rounded-md text-[#0A66C2] hover:bg-sky-50 dark:text-sky-400 dark:hover:bg-sky-400/10"
    >
      <LinkedInIcon className="size-4" />
    </a>
  );
}
