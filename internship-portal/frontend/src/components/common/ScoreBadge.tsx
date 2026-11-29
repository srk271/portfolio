import clsx from "clsx";
import { scoreTone } from "@/api/labels";
import { Badge } from "@/components/ui/Badge";
import { Tooltip } from "@/components/ui/Tooltip";

export interface ScoreBadgeProps {
  score: number | null;
  /** Shown in a tooltip (e.g. `priority_explanation`, `relevance_explanation`). */
  explanation?: string | null;
  label?: string;
  size?: "sm" | "md";
  className?: string;
}

/** Score out of 10, coloured per `scoreTone` (API.md §3.1): 9–10 green, 7–8 lime, 5–6 amber, 0–4 red. */
export function ScoreBadge({ score, explanation, label = "Score", size = "sm", className }: ScoreBadgeProps) {
  const tone = scoreTone(score);
  const text = score === null ? "—" : `${score}/10`;
  const aria = score === null ? `${label}: not scored` : `${label}: ${score} out of 10`;
  const badge = (
    <Badge
      tone={tone}
      size={size}
      aria-label={aria}
      className={clsx("tabular-nums", explanation && "cursor-help underline decoration-current/30 decoration-dotted underline-offset-2", className)}
    >
      {text}
    </Badge>
  );
  if (!explanation) return badge;
  return (
    <Tooltip focusable content={<span className="whitespace-pre-line">{explanation}</span>}>
      {badge}
    </Tooltip>
  );
}
