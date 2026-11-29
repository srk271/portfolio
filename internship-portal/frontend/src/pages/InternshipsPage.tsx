import { Briefcase, SearchX } from "lucide-react";
import { useOpportunities, useOpportunityFacets } from "@/api/hooks/useOpportunities";
import { APPLICATION_STATUS_LABELS, DOMAIN_GROUP_LABELS, DOMAIN_LABELS, OPPORTUNITY_STATUS_LABELS, SEASON_LABELS } from "@/api/labels";
import type { DomainGroup, OpportunityDomain, OpportunityStatus } from "@/api/types";
import { ALL_DOMAINS, DOMAIN_GROUP_DOMAINS } from "@/lib/constants";
import { useUrlState } from "@/lib/useUrlState";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { SearchInput } from "@/components/common/SearchInput";
import { OpportunityTable } from "@/components/opportunities/OpportunityTable";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Label } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Chip, Toggle } from "@/components/ui/Toggle";

type ChipDef = { kind: "group"; value: DomainGroup; label: string } | { kind: "domain"; value: OpportunityDomain; label: string };

/** Primary domain chips (a mix of DATABASE.md §2.3 groups and single domains). */
const PRIMARY_CHIPS: ChipDef[] = [
  { kind: "group", value: "finance", label: "Finance" },
  { kind: "group", value: "m_and_a", label: "M&A" },
  { kind: "domain", value: "private_equity", label: "Private Equity" },
  { kind: "domain", value: "venture_capital", label: "Venture Capital" },
  { kind: "domain", value: "investment_banking", label: "Investment Banking" },
  { kind: "group", value: "consulting", label: "Consulting" },
  { kind: "group", value: "strategy", label: "Strategy" },
  { kind: "domain", value: "corporate_finance", label: "Corporate Finance" },
  { kind: "domain", value: "equity_research", label: "Equity Research" },
];

const DEFAULT_STATUSES: OpportunityStatus[] = ["currently_open", "not_yet_open", "unverified", "networking_only"];

const SORT_OPTIONS = [
  { value: "deadline", label: "Deadline (soonest first)" },
  { value: "-deadline", label: "Deadline (latest first)" },
  { value: "-relevance_score", label: "Relevance (high → low)" },
  { value: "company_name", label: "Company (A → Z)" },
  { value: "title", label: "Title (A → Z)" },
  { value: "status", label: "Status" },
  { value: "-last_checked_at", label: "Recently checked" },
  { value: "-created_at", label: "Newest first" },
];

export default function InternshipsPage() {
  const { state, setState, reset, isFiltered } = useUrlState({
    q: "",
    domain_group: [] as string[],
    domain: [] as string[],
    status: DEFAULT_STATUSES as string[],
    season: [] as string[],
    application_status: [] as string[],
    deadline_from: "",
    deadline_to: "",
    show_hidden: false,
    sort: "deadline",
    page: 1,
  });

  // Chips use OR semantics: groups are expanded client-side and sent as one `domain` list.
  const domainUnion = [
    ...new Set([
      ...(state.domain as OpportunityDomain[]),
      ...(state.domain_group as DomainGroup[]).flatMap((g) => DOMAIN_GROUP_DOMAINS[g] ?? []),
    ]),
  ];
  const shortlisted = state.show_hidden ? "all" : "true";
  const facets = useOpportunityFacets(shortlisted);
  const query = useOpportunities({
    q: state.q,
    domain: domainUnion,
    status: state.status,
    season: state.season,
    application_status: state.application_status,
    deadline_from: state.deadline_from,
    deadline_to: state.deadline_to,
    shortlisted,
    sort: state.sort,
    page: state.page,
    page_size: 25,
  });
  const listEmpty = query.data?.total === 0;
  const allFacets = useOpportunityFacets("all");
  const nothingTracked = listEmpty && allFacets.data !== undefined && allFacets.data.statuses.every((s) => s.count === 0);

  const domainCounts = new Map((facets.data?.domains ?? []).map((f) => [f.value, f.count]));
  const chipCount = (chip: ChipDef) =>
    facets.data
      ? chip.kind === "domain"
        ? (domainCounts.get(chip.value) ?? 0)
        : DOMAIN_GROUP_DOMAINS[chip.value].reduce((sum, d) => sum + (domainCounts.get(d) ?? 0), 0)
      : undefined;

  const isSelected = (chip: ChipDef) => (chip.kind === "group" ? state.domain_group.includes(chip.value) : state.domain.includes(chip.value));
  const toggleChip = (chip: ChipDef) => {
    if (chip.kind === "group") {
      const next = isSelected(chip) ? state.domain_group.filter((g) => g !== chip.value) : [...state.domain_group, chip.value];
      setState({ domain_group: next });
    } else {
      const next = isSelected(chip) ? state.domain.filter((d) => d !== chip.value) : [...state.domain, chip.value];
      setState({ domain: next });
    }
  };
  const extraChips: ChipDef[] = [
    ...(state.domain_group as DomainGroup[])
      .filter((g) => g in DOMAIN_GROUP_LABELS && !PRIMARY_CHIPS.some((c) => c.kind === "group" && c.value === g))
      .map((g): ChipDef => ({ kind: "group", value: g, label: DOMAIN_GROUP_LABELS[g] })),
    ...(state.domain as OpportunityDomain[])
      .filter((d) => d in DOMAIN_LABELS && !PRIMARY_CHIPS.some((c) => c.kind === "domain" && c.value === d))
      .map((d): ChipDef => ({ kind: "domain", value: d, label: DOMAIN_LABELS[d] })),
  ];
  const moreDomainOptions = ALL_DOMAINS.filter((d) => !state.domain.includes(d)).map((d) => ({
    value: d,
    label: `${DOMAIN_LABELS[d]}${domainCounts.has(d) ? ` (${domainCounts.get(d)})` : ""}`,
  }));
  const noDomainFilter = state.domain.length === 0 && state.domain_group.length === 0;

  const statusCounts = new Map((facets.data?.statuses ?? []).map((f) => [f.value, f.count]));
  const seasonCounts = new Map((facets.data?.seasons ?? []).map((f) => [f.value, f.count]));

  return (
    <div className="space-y-4">
      <Card>
        <div className="space-y-4 p-4 sm:p-5">
          <fieldset>
            <legend className="mb-2 text-xs font-medium text-zinc-600 dark:text-zinc-400">Domain</legend>
            <div className="flex flex-wrap gap-2">
              <Chip selected={noDomainFilter} onClick={() => setState({ domain: [], domain_group: [] })}>
                All domains
              </Chip>
              {[...PRIMARY_CHIPS, ...extraChips].map((chip) => (
                <Chip key={`${chip.kind}-${chip.value}`} selected={isSelected(chip)} onClick={() => toggleChip(chip)} count={chipCount(chip)}>
                  {chip.label}
                </Chip>
              ))}
              <Select
                aria-label="Add another domain"
                className="w-44"
                size="sm"
                placeholder="+ More domains"
                options={moreDomainOptions}
                value=""
                onChange={(e) => {
                  if (e.target.value) setState({ domain: [...state.domain, e.target.value] });
                }}
              />
            </div>
          </fieldset>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <SearchInput
              className="sm:col-span-2"
              label="Search internships"
              placeholder="Search title, company, location or description"
              value={state.q}
              onChange={(q) => setState({ q }, { replace: true })}
            />
            <MultiSelect
              label="Status"
              allText="Any status"
              options={optionsFrom(OPPORTUNITY_STATUS_LABELS).map((o) => ({ ...o, count: statusCounts.get(o.value) }))}
              value={state.status}
              onChange={(status) => setState({ status })}
            />
            <Select aria-label="Sort internships" options={SORT_OPTIONS} value={state.sort} onChange={(e) => setState({ sort: e.target.value })} />
            <MultiSelect
              label="Season"
              options={optionsFrom(SEASON_LABELS).map((o) => ({ ...o, count: seasonCounts.get(o.value) }))}
              value={state.season}
              onChange={(season) => setState({ season })}
            />
            <MultiSelect
              label="Application"
              options={optionsFrom(APPLICATION_STATUS_LABELS)}
              value={state.application_status}
              onChange={(application_status) => setState({ application_status })}
            />
            <div className="grid grid-cols-2 gap-3 sm:col-span-2">
              <div className="min-w-0">
                <Label htmlFor="deadline-from" className="sr-only">
                  Deadline from
                </Label>
                <Input id="deadline-from" type="date" title="Deadline from" value={state.deadline_from} onChange={(e) => setState({ deadline_from: e.target.value })} />
              </div>
              <div className="min-w-0">
                <Label htmlFor="deadline-to" className="sr-only">
                  Deadline to
                </Label>
                <Input id="deadline-to" type="date" title="Deadline to" value={state.deadline_to} onChange={(e) => setState({ deadline_to: e.target.value })} />
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Toggle
              checked={state.show_hidden}
              onChange={(show_hidden) => setState({ show_hidden })}
              label="Show non-shortlisted roles"
              description="Includes low-relevance roles (score below 5) that are hidden by default"
            />
            {isFiltered && (
              <Button variant="ghost" size="sm" onClick={reset}>
                Reset filters
              </Button>
            )}
          </div>
          {(state.deadline_from || state.deadline_to) && (
            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              Deadline between {state.deadline_from || "any"} and {state.deadline_to || "any"}.
            </p>
          )}
        </div>
      </Card>

      <Card>
        <QueryView query={query} loading={<TableSkeleton rows={8} columns={8} />} errorClassName="m-4">
          {(data) =>
            data.items.length === 0 ? (
              nothingTracked || (!isFiltered && allFacets.isPending) ? (
                <EmptyState
                  icon={<Briefcase className="size-5" aria-hidden="true" />}
                  title="No internships tracked yet. Internships are found when you research companies or job links."
                  action={
                    <ButtonLink to="/research" variant="primary">
                      Start research
                    </ButtonLink>
                  }
                />
              ) : (
                <EmptyState
                  icon={<SearchX className="size-5" aria-hidden="true" />}
                  title="No internships match these filters."
                  description={
                    state.show_hidden
                      ? "Try widening the status, domain or deadline filters."
                      : "Low-relevance roles (score below 5) are hidden by default. Turn on “Show non-shortlisted roles” to include them, or include Closed in the status filter."
                  }
                  action={
                    <>
                      {!state.show_hidden && <Button onClick={() => setState({ show_hidden: true })}>Show non-shortlisted roles</Button>}
                      {isFiltered && <Button onClick={reset}>Reset filters</Button>}
                    </>
                  }
                />
              )
            ) : (
              <>
                <OpportunityTable opportunities={data.items} sort={state.sort} onSort={(sort) => setState({ sort })} />
                <Pagination
                  page={state.page}
                  pages={data.pages}
                  total={data.total}
                  pageSize={data.page_size}
                  onPageChange={(page) => setState({ page })}
                  noun="internships"
                />
              </>
            )
          }
        </QueryView>
      </Card>
    </div>
  );
}
