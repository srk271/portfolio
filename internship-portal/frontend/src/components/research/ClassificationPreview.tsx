import { Sparkles } from "lucide-react";
import { INPUT_TYPE_LABELS } from "@/api/labels";
import type { ClassifiedLine, InputType } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Table, TableContainer, TBody, TD, TH, THead, TR } from "@/components/ui/Table";

const SHORT_NOUN: Partial<Record<InputType, string>> = {
  company_name: "company",
  person_name: "person",
  role_title: "role",
  free_text: "free text",
};

function ambiguousLabel(candidates: InputType[]): string {
  if (candidates.length === 0) return "Ambiguous: AI will decide";
  const nouns = candidates.map((c) => SHORT_NOUN[c] ?? INPUT_TYPE_LABELS[c].toLowerCase());
  return `Ambiguous: AI will decide (${nouns.join(" or ")})`;
}

function extractedHint(line: ClassifiedLine): string | null {
  const e = line.extracted;
  const parts: string[] = [];
  if (e.name_guess) parts.push(`name: ${e.name_guess}`);
  if (e.company_name) parts.push(`company: ${e.company_name}`);
  if (e.person_name && e.person_name !== e.name_guess) parts.push(`person: ${e.person_name}`);
  if (e.role_title) parts.push(`role: ${e.role_title}`);
  if (e.location_hint) parts.push(`location: ${e.location_hint}`);
  if (e.linkedin_job_id) parts.push(`job id: ${e.linkedin_job_id}`);
  return parts.length ? parts.join(" · ") : null;
}

export function ClassificationPreview({ lines }: { lines: ClassifiedLine[] }) {
  if (lines.length === 0) return null;
  return (
    <TableContainer className="rounded-lg border border-zinc-200 dark:border-zinc-800">
      <Table>
        <caption className="sr-only">Detected input types</caption>
        <THead>
          <tr>
            <TH className="w-12">Line</TH>
            <TH>Input</TH>
            <TH>Detected type</TH>
          </tr>
        </THead>
        <TBody>
          {lines.map((line) => {
            const hint = extractedHint(line);
            return (
              <TR key={line.line_number}>
                <TD className="text-zinc-500 tabular-nums">{line.line_number}</TD>
                <TD className="max-w-[16rem] sm:max-w-md">
                  <p className="truncate font-medium text-zinc-900 dark:text-zinc-100" title={line.text}>
                    {line.text}
                  </p>
                  {hint && <p className="truncate text-xs text-zinc-500 dark:text-zinc-400">{hint}</p>}
                </TD>
                <TD>
                  {line.input_type ? (
                    <Badge tone="indigo">{INPUT_TYPE_LABELS[line.input_type]}</Badge>
                  ) : (
                    <Badge tone="violet" icon={<Sparkles className="size-3 shrink-0" aria-hidden="true" />}>
                      {ambiguousLabel(line.candidates)}
                    </Badge>
                  )}
                </TD>
              </TR>
            );
          })}
        </TBody>
      </Table>
    </TableContainer>
  );
}
