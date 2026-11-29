import { Info, Loader2, Telescope } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { useClassify } from "@/api/hooks/useResearch";
import { ACCEPTED_INPUTS } from "@/lib/constants";
import { useDebouncedValue } from "@/lib/useDebounce";
import { Button } from "@/components/ui/Button";
import { Textarea } from "@/components/ui/Input";
import { ClassificationPreview } from "./ClassificationPreview";

export const RESEARCH_PLACEHOLDER =
  'One input per line, e.g. a company name, a LinkedIn profile or job URL, a job posting link, a careers page, a person\'s name, or a role like "M&A Analyst Intern"';

export interface ResearchInputBoxProps {
  onSubmit: (text: string) => void;
  submitting: boolean;
  disabled: boolean;
  disabledReason?: string;
  maxInputs: number | null;
}

export function ResearchInputBox({ onSubmit, submitting, disabled, disabledReason, maxInputs }: ResearchInputBoxProps) {
  const [text, setText] = useState("");
  const debounced = useDebouncedValue(text, 400);
  const classify = useClassify(debounced);
  const textareaId = useId();
  const helpId = useId();

  const lineCount = text.split("\n").filter((l) => l.trim()).length;
  const overLimit = maxInputs !== null && lineCount > maxInputs;
  const canSubmit = lineCount > 0 && !submitting && !disabled;
  const previewLines = debounced.trim() ? (classify.data?.lines ?? []) : [];

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    onSubmit(text);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label htmlFor={textareaId} className="mb-1.5 block text-sm font-medium text-zinc-800 dark:text-zinc-200">
          What should we research?
        </label>
        <Textarea
          id={textareaId}
          aria-describedby={helpId}
          rows={6}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={RESEARCH_PLACEHOLDER}
          className="min-h-36 resize-y font-[450]"
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) handleSubmit(e);
          }}
          spellCheck={false}
        />
        <div id={helpId} className="mt-2 space-y-2 text-xs text-zinc-500 dark:text-zinc-400">
          <p className="flex items-start gap-1.5">
            <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
            <span>
              One input per line{maxInputs !== null ? `, up to ${maxInputs} per batch` : ""}. Each line becomes its own research
              job. Accepted inputs:
            </span>
          </p>
          <ul className="flex flex-wrap gap-1.5 pl-5" aria-label="Accepted input types">
            {ACCEPTED_INPUTS.map((input) => (
              <li
                key={input.label}
                title={input.example}
                className="rounded-md bg-zinc-100 px-2 py-0.5 font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300"
              >
                {input.label}
              </li>
            ))}
          </ul>
        </div>
      </div>

      {previewLines.length > 0 && (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-xs font-medium text-zinc-600 dark:text-zinc-400">
            Detected input types
            {classify.isFetching && <Loader2 className="size-3.5 animate-spin" aria-label="Updating preview" />}
          </div>
          <ClassificationPreview lines={previewLines} />
        </div>
      )}
      {classify.isError && debounced.trim() && (
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Live type preview is unavailable right now ({classify.error.message}). You can still submit.
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className={overLimit ? "text-xs font-medium text-amber-700 dark:text-amber-400" : "text-xs text-zinc-500 dark:text-zinc-400"}>
          {lineCount === 0
            ? "Nothing to research yet."
            : `${lineCount} ${lineCount === 1 ? "input" : "inputs"}${maxInputs !== null ? ` of ${maxInputs} max` : ""}`}
          {overLimit && " — lines beyond the limit will be skipped."}
          {disabled && disabledReason && <span className="ml-1 font-medium text-amber-700 dark:text-amber-400">{disabledReason}</span>}
        </p>
        <Button
          type="submit"
          variant="primary"
          disabled={!canSubmit}
          loading={submitting}
          icon={<Telescope className="size-4" aria-hidden="true" />}
        >
          Research
        </Button>
      </div>
    </form>
  );
}
