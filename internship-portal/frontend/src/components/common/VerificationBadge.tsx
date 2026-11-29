import clsx from "clsx";
import { BadgeCheck, CircleSlash, Globe, Sigma } from "lucide-react";
import type { ReactNode } from "react";
import { VERIFICATION_LABELS } from "@/api/labels";
import type { VerificationStatus } from "@/api/types";
import { Badge, type Tone } from "@/components/ui/Badge";
import { Tooltip } from "@/components/ui/Tooltip";
import { ExternalLink } from "./ExternalLink";

const SPEC: Record<VerificationStatus, { tone: Tone; icon: ReactNode; tip: string; dashed?: boolean }> = {
  verified: {
    tone: "green",
    icon: <BadgeCheck className="size-3 shrink-0" aria-hidden="true" />,
    tip: "Seen verbatim on the company's own website during research.",
  },
  public_unverified: {
    tone: "amber",
    icon: <Globe className="size-3 shrink-0" aria-hidden="true" />,
    tip: "Seen verbatim on a public third-party page (conference, news, directory) but not on the company's own site.",
  },
  estimated: {
    tone: "orange",
    icon: <Sigma className="size-3 shrink-0" aria-hidden="true" />,
    tip: "Estimated from the company's email pattern — see source",
    dashed: true,
  },
  not_available: {
    tone: "gray",
    icon: <CircleSlash className="size-3 shrink-0" aria-hidden="true" />,
    tip: "No public address was found.",
  },
};

export function VerificationBadge({ status, className }: { status: VerificationStatus; className?: string }) {
  const spec = SPEC[status];
  return (
    <Tooltip focusable content={spec.tip}>
      <Badge tone={spec.tone} icon={spec.icon} dashed={spec.dashed} className={clsx("cursor-help", className)}>
        {VERIFICATION_LABELS[status]}
      </Badge>
    </Tooltip>
  );
}

export interface EmailWithStatusProps {
  email: string | null;
  status: VerificationStatus;
  sourceUrl?: string | null;
  pattern?: string | null;
  layout?: "stack" | "inline";
}

/**
 * Email address + verification badge. Estimated addresses are rendered muted and italic with a
 * "≈" prefix and are never styled like verified ones.
 */
export function EmailWithStatus({ email, status, sourceUrl, pattern, layout = "stack" }: EmailWithStatusProps) {
  const showEmail = email && status !== "not_available";
  return (
    <div className={clsx("min-w-0", layout === "stack" ? "flex flex-col items-start gap-1" : "flex flex-wrap items-center gap-2")}>
      {showEmail &&
        (status === "estimated" ? (
          <span className="max-w-full truncate text-sm text-zinc-500 italic dark:text-zinc-400" title={`Estimated: ${email}`}>
            <span aria-hidden="true">≈ </span>
            {email}
          </span>
        ) : (
          <ExternalLink href={`mailto:${email}`} className="max-w-full truncate text-sm font-medium" showIcon={false}>
            {email}
          </ExternalLink>
        ))}
      <VerificationBadge status={status} />
      {status === "estimated" && (pattern || sourceUrl) && (
        <span className="text-xs text-zinc-500 dark:text-zinc-400">
          {pattern && (
            <>
              Pattern <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono text-[11px] dark:bg-zinc-800">{pattern}</code>
            </>
          )}
          {pattern && sourceUrl && " · "}
          {sourceUrl && (
            <ExternalLink href={sourceUrl} className="text-xs">
              pattern evidence
            </ExternalLink>
          )}
        </span>
      )}
    </div>
  );
}
