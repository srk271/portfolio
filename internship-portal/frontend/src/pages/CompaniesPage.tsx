import { Building2, SearchX } from "lucide-react";
import { useCompanies, useCompanyFacets } from "@/api/hooks/useCompanies";
import { HIRING_STATUS_LABELS, INDIA_PRESENCE_LABELS, RESEARCH_DEPTH_LABELS } from "@/api/labels";
import { useUrlState } from "@/lib/useUrlState";
import { CompanyTable } from "@/components/companies/CompanyTable";
import { FilterPanel } from "@/components/common/FilterPanel";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { SearchInput } from "@/components/common/SearchInput";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Select, optionsFrom } from "@/components/ui/Select";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Toggle } from "@/components/ui/Toggle";

const SORT_OPTIONS = [
  { value: "-priority_score", label: "Priority (high → low)" },
  { value: "priority_score", label: "Priority (low → high)" },
  { value: "name", label: "Name (A → Z)" },
  { value: "-name", label: "Name (Z → A)" },
  { value: "-last_researched_at", label: "Recently researched" },
  { value: "-open_opportunities_count", label: "Most open internships" },
  { value: "-contacts_count", label: "Most contacts" },
  { value: "-created_at", label: "Newest first" },
];

const MIN_PRIORITY_OPTIONS = [
  { value: "", label: "Any priority" },
  ...[9, 8, 7, 6, 5, 4, 3].map((n) => ({ value: String(n), label: `${n}+ / 10` })),
];

export default function CompaniesPage() {
  const { state, setState, reset, isFiltered, activeCount } = useUrlState({
    q: "",
    industry: [] as string[],
    hiring_status: [] as string[],
    research_depth: "",
    india_presence: [] as string[],
    min_priority: "",
    has_open_opportunities: false,
    sort: "-priority_score",
    page: 1,
  });
  const facets = useCompanyFacets();
  const query = useCompanies({
    q: state.q,
    industry: state.industry,
    hiring_status: state.hiring_status,
    research_depth: state.research_depth,
    india_presence: state.india_presence,
    min_priority: state.min_priority,
    has_open_opportunities: state.has_open_opportunities ? true : undefined,
    sort: state.sort,
    page: state.page,
    page_size: 25,
  });

  const industryOptions = (facets.data?.industries ?? []).map((f) => ({ value: f.value, label: f.value, count: f.count }));
  const hiringCounts = new Map((facets.data?.hiring_statuses ?? []).map((f) => [f.value, f.count]));
  const hiringOptions = optionsFrom(HIRING_STATUS_LABELS).map((o) => ({ ...o, count: hiringCounts.get(o.value) }));
  const indiaOptions = optionsFrom(INDIA_PRESENCE_LABELS);
  const depthCounts = new Map((facets.data?.research_depths ?? []).map((f) => [f.value, f.count]));
  const depthOptions = optionsFrom(RESEARCH_DEPTH_LABELS).map((o) => ({
    value: o.value,
    label: depthCounts.has(o.value) ? `${o.label} (${depthCounts.get(o.value)})` : o.label,
  }));

  return (
    <div className="space-y-4">
      <FilterPanel
        activeCount={activeCount}
        search={
          <SearchInput
            label="Search companies"
            placeholder="Search name, domain, industry or HQ"
            value={state.q}
            onChange={(q) => setState({ q }, { replace: true })}
          />
        }
        footer={
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Toggle
              checked={state.has_open_opportunities}
              onChange={(has_open_opportunities) => setState({ has_open_opportunities })}
              label="Has open internships"
            />
            {isFiltered && (
              <Button variant="ghost" size="sm" onClick={reset}>
                Clear all filters
              </Button>
            )}
          </div>
        }
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <MultiSelect
            label="Industry"
            options={industryOptions}
            value={state.industry}
            onChange={(industry) => setState({ industry })}
            emptyText={facets.isError ? "Couldn't load industries" : "No industries yet"}
          />
          <MultiSelect label="Hiring" options={hiringOptions} value={state.hiring_status} onChange={(hiring_status) => setState({ hiring_status })} />
          <MultiSelect label="India" options={indiaOptions} value={state.india_presence} onChange={(india_presence) => setState({ india_presence })} />
          <Select
            aria-label="Research depth"
            options={depthOptions}
            placeholder="Any research depth"
            value={state.research_depth}
            onChange={(e) => setState({ research_depth: e.target.value })}
          />
          <Select
            aria-label="Minimum priority"
            options={MIN_PRIORITY_OPTIONS}
            value={state.min_priority}
            onChange={(e) => setState({ min_priority: e.target.value })}
          />
          <Select aria-label="Sort companies" options={SORT_OPTIONS} value={state.sort} onChange={(e) => setState({ sort: e.target.value })} />
        </div>
      </FilterPanel>

      <Card>
        <QueryView query={query} loading={<TableSkeleton rows={8} columns={7} />} errorClassName="m-4">
          {(data) =>
            data.items.length === 0 ? (
              isFiltered ? (
                <EmptyState
                  icon={<SearchX className="size-5" aria-hidden="true" />}
                  title="No companies match these filters."
                  action={<Button onClick={reset}>Clear filters</Button>}
                />
              ) : (
                <EmptyState
                  icon={<Building2 className="size-5" aria-hidden="true" />}
                  title="No companies yet. Companies appear here after you run research."
                  action={
                    <ButtonLink to="/research" variant="primary">
                      Start research
                    </ButtonLink>
                  }
                />
              )
            ) : (
              <>
                <CompanyTable companies={data.items} sort={state.sort} onSort={(sort) => setState({ sort })} />
                <Pagination
                  page={state.page}
                  pages={data.pages}
                  total={data.total}
                  pageSize={data.page_size}
                  onPageChange={(page) => setState({ page })}
                  noun="companies"
                />
              </>
            )
          }
        </QueryView>
      </Card>
    </div>
  );
}
