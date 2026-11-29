import clsx from "clsx";
import { CircleCheck, CircleX, Cpu, Database, Gauge, Info, KeyRound, Lock, Mail, Server, Sheet, ShieldCheck, Users } from "lucide-react";
import type { ReactNode } from "react";
import { useSettings } from "@/api/hooks/useSettings";
import type { IntegrationStatus, SettingsResponse } from "@/api/types";
import { formatCost, formatNumber } from "@/lib/format";
import { Banner } from "@/components/common/Banners";
import { DefinitionList } from "@/components/common/Display";
import { QueryView } from "@/components/common/QueryView";
import { Badge } from "@/components/ui/Badge";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { CardSkeleton } from "@/components/ui/Skeleton";

function YesNo({ ok, yes = "Yes", no = "No" }: { ok: boolean; yes?: string; no?: string }) {
  return (
    <span className={clsx("inline-flex items-center gap-1.5 font-medium", ok ? "text-emerald-700 dark:text-emerald-400" : "text-zinc-600 dark:text-zinc-400")}>
      {ok ? <CircleCheck className="size-4" aria-hidden="true" /> : <CircleX className="size-4" aria-hidden="true" />}
      {ok ? yes : no}
    </span>
  );
}

function Code({ children }: { children: ReactNode }) {
  return <code className="rounded bg-zinc-100 px-1.5 py-0.5 font-mono text-xs text-zinc-800 dark:bg-zinc-800 dark:text-zinc-200">{children}</code>;
}

function IntegrationCard({ title, icon, status, extra }: { title: string; icon: ReactNode; status: IntegrationStatus; extra?: ReactNode }) {
  return (
    <div className="flex flex-col gap-3 rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="flex size-8 items-center justify-center rounded-lg bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">{icon}</span>
          <p className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">{title}</p>
        </div>
        {status.connected ? (
          <Badge tone="green" icon={<CircleCheck className="size-3" aria-hidden="true" />}>
            Connected
          </Badge>
        ) : status.available_in_phase !== null ? (
          <Badge tone="gray">Not connected · Phase {status.available_in_phase}</Badge>
        ) : (
          <Badge tone="amber">Not connected</Badge>
        )}
      </div>
      <p className="text-xs leading-5 text-zinc-600 dark:text-zinc-400">{status.description}</p>
      {extra}
    </div>
  );
}

function AnthropicCard({ s }: { s: SettingsResponse }) {
  const a = s.anthropic;
  return (
    <Card>
      <CardHeader
        title="Anthropic (Claude)"
        description="The only credential the app needs. The key value is never displayed or sent to the browser."
        icon={<KeyRound className="size-4" aria-hidden="true" />}
        actions={
          a.configured ? (
            <Badge tone="green" size="md" icon={<CircleCheck className="size-3.5" aria-hidden="true" />}>
              Configured
            </Badge>
          ) : (
            <Badge tone="red" size="md" icon={<CircleX className="size-3.5" aria-hidden="true" />}>
              Not configured
            </Badge>
          )
        }
      />
      <CardBody className="space-y-5">
        {!a.configured && (
          <Banner tone="warning" title="ANTHROPIC_API_KEY is not set">
            <p>{a.setup_hint ?? "Create internship-portal/.env with ANTHROPIC_API_KEY=sk-ant-... and restart the backend."}</p>
          </Banner>
        )}
        <DefinitionList
          items={[
            { label: "API key", value: <YesNo ok={a.configured} yes="Configured" no="Not configured" /> },
            { label: "Research model", value: <Code>{a.model}</Code> },
            { label: "Fast model (classification)", value: <Code>{a.fast_model}</Code> },
            { label: "Structuring model", value: <Code>{a.extract_model}</Code> },
            { label: "Research effort", value: a.research_effort },
            { label: "Web tools", value: <span className="flex flex-wrap gap-1.5"><Code>{a.web_search_tool}</Code><Code>{a.web_fetch_tool}</Code></span> },
            { label: "Dynamic filtering", value: <YesNo ok={a.dynamic_filtering} yes="On" no="Off" /> },
            { label: "Refusal fallback", value: a.refusal_fallback === "default" ? "Server-side fallback" : "Off" },
          ]}
        />
      </CardBody>
    </Card>
  );
}

function SettingsView({ s }: { s: SettingsResponse }) {
  const l = s.research_limits;
  return (
    <div className="space-y-6">
      <AnthropicCard s={s} />

      <section aria-labelledby="integrations-heading" className="space-y-3">
        <h2 id="integrations-heading" className="text-sm font-semibold text-zinc-900 dark:text-zinc-100">
          Integrations
        </h2>
        <div className="grid gap-4 md:grid-cols-3">
          <IntegrationCard title="Gmail" icon={<Mail className="size-4" aria-hidden="true" />} status={s.integrations.gmail} />
          <IntegrationCard title="Google Sheets" icon={<Sheet className="size-4" aria-hidden="true" />} status={s.integrations.google_sheets} />
          <IntegrationCard title="Supabase Auth" icon={<Users className="size-4" aria-hidden="true" />} status={s.integrations.supabase_auth} />
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Research limits" description="Per-job budgets and daily caps" icon={<Gauge className="size-4" aria-hidden="true" />} />
          <CardBody>
            <DefinitionList
              items={[
                { label: "Web searches per job", value: formatNumber(l.max_searches_per_job) },
                { label: "Web fetches per job", value: formatNumber(l.max_fetches_per_job) },
                { label: "Continuations per stage", value: formatNumber(l.max_continuations_per_stage) },
                { label: "Max output tokens per call", value: formatNumber(l.max_output_tokens_per_call) },
                { label: "Fetch max content tokens", value: formatNumber(l.fetch_max_content_tokens) },
                { label: "Max input tokens per job", value: formatNumber(l.max_input_tokens_per_job) },
                { label: "Daily job limit", value: l.daily_job_limit === 0 ? "Unlimited" : formatNumber(l.daily_job_limit) },
                { label: "Daily cost limit", value: l.daily_cost_limit_usd === 0 ? "Unlimited" : formatCost(l.daily_cost_limit_usd) },
                { label: "Inputs per batch", value: formatNumber(l.max_inputs_per_batch) },
              ]}
            />
          </CardBody>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Today's usage" icon={<Cpu className="size-4" aria-hidden="true" />} />
            <CardBody>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">Jobs today</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">
                    {formatNumber(s.usage_today.jobs)}
                    {l.daily_job_limit > 0 && <span className="text-sm font-normal text-zinc-500"> / {formatNumber(l.daily_job_limit)}</span>}
                  </p>
                </div>
                <div>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">Estimated cost today</p>
                  <p className="mt-1 text-2xl font-semibold tabular-nums">
                    {formatCost(s.usage_today.estimated_cost_usd)}
                    {l.daily_cost_limit_usd > 0 && <span className="text-sm font-normal text-zinc-500"> / {formatCost(l.daily_cost_limit_usd)}</span>}
                  </p>
                </div>
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="System" icon={<Server className="size-4" aria-hidden="true" />} />
            <CardBody>
              <DefinitionList
                items={[
                  { label: "Version", value: <Code>{s.version}</Code> },
                  {
                    label: "Background worker",
                    value: s.worker.enabled ? <YesNo ok={s.worker.alive} yes={`Running (${s.worker.concurrency} thread${s.worker.concurrency === 1 ? "" : "s"})`} no="Not running" /> : "Disabled",
                  },
                  {
                    label: "Password protection",
                    value: (
                      <span className="inline-flex items-center gap-1.5">
                        {s.auth.enabled ? <Lock className="size-4 text-emerald-600" aria-hidden="true" /> : <ShieldCheck className="size-4 text-zinc-400" aria-hidden="true" />}
                        {s.auth.enabled ? "Enabled" : "Disabled (single-user local mode)"}
                      </span>
                    ),
                  },
                  {
                    label: "Database",
                    value: (
                      <span className="inline-flex items-center gap-1.5">
                        <Database className="size-4 text-zinc-400" aria-hidden="true" />
                        {s.database.backend === "sqlite" ? "SQLite" : "PostgreSQL"} · <Code>{s.database.location}</Code>
                      </span>
                    ),
                    wide: true,
                  },
                ]}
              />
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const query = useSettings();
  return (
    <div className="space-y-6">
      <Banner tone="info" icon={<Info className="size-5 shrink-0 text-sky-500" aria-hidden="true" />} title="Settings are read-only here">
        <p>
          Change settings in <Code>internship-portal/.env</Code> (see <Code>.env.example</Code>) and restart the backend for them to take effect. Secret
          values are never shown or requested on this page.
        </p>
      </Banner>
      <QueryView
        query={query}
        loading={
          <div className="space-y-6">
            <CardSkeleton />
            <div className="grid gap-4 md:grid-cols-3">
              <CardSkeleton />
              <CardSkeleton />
              <CardSkeleton />
            </div>
          </div>
        }
      >
        {(s) => <SettingsView s={s} />}
      </QueryView>
    </div>
  );
}
