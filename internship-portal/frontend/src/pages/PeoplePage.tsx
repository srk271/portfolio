import { SearchX, Users } from "lucide-react";
import { useContactFacets, useContacts } from "@/api/hooks/useContacts";
import { OUTREACH_PRIORITY_LABELS, OUTREACH_STATUS_LABELS, ROLE_CATEGORY_LABELS, VERIFICATION_LABELS } from "@/api/labels";
import { useUrlState } from "@/lib/useUrlState";
import { ContactTable } from "@/components/contacts/ContactTable";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { SearchInput } from "@/components/common/SearchInput";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Input";
import { Select, optionsFrom } from "@/components/ui/Select";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Toggle } from "@/components/ui/Toggle";

const SORT_OPTIONS = [
  { value: "-relevance_score", label: "Relevance (high → low)" },
  { value: "full_name", label: "Name (A → Z)" },
  { value: "company_name", label: "Company (A → Z)" },
  { value: "next_follow_up_on", label: "Next follow-up (soonest)" },
  { value: "-last_contacted_on", label: "Last contacted (recent)" },
  { value: "outreach_status", label: "Outreach status" },
  { value: "-created_at", label: "Newest first" },
];

const MIN_RELEVANCE = [{ value: "", label: "Any relevance" }, ...[9, 8, 7, 6, 5].map((n) => ({ value: String(n), label: `${n}+ / 10` }))];

function withCounts<V extends string>(labels: Record<V, string>, facets: { value: V; count: number }[] | undefined) {
  const counts = new Map((facets ?? []).map((f) => [f.value, f.count]));
  return optionsFrom(labels).map((o) => ({ ...o, count: counts.get(o.value) }));
}

export default function PeoplePage() {
  const { state, setState, reset, isFiltered } = useUrlState({
    q: "",
    role_category: [] as string[],
    department: "",
    email_status: [] as string[],
    outreach_status: [] as string[],
    outreach_priority: [] as string[],
    min_relevance: "",
    top_only: false,
    has_email: false,
    follow_up_due: false,
    sort: "-relevance_score",
    page: 1,
  });
  const facets = useContactFacets();
  const query = useContacts({
    q: state.q,
    role_category: state.role_category,
    department: state.department,
    email_status: state.email_status,
    outreach_status: state.outreach_status,
    outreach_priority: state.outreach_priority,
    min_relevance: state.min_relevance,
    top_only: state.top_only || undefined,
    has_email: state.has_email || undefined,
    follow_up_due: state.follow_up_due || undefined,
    sort: state.sort,
    page: state.page,
    page_size: 25,
  });

  const departments = facets.data?.departments ?? [];

  return (
    <div className="space-y-4">
      <Card>
        <div className="space-y-3 p-4 sm:p-5">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <SearchInput
              className="sm:col-span-2"
              label="Search contacts"
              placeholder="Search name, designation, department, company or email"
              value={state.q}
              onChange={(q) => setState({ q }, { replace: true })}
            />
            <MultiSelect
              label="Designation"
              options={withCounts(ROLE_CATEGORY_LABELS, facets.data?.role_categories)}
              value={state.role_category}
              onChange={(role_category) => setState({ role_category })}
            />
            <div className="min-w-0">
              <Input
                aria-label="Department contains"
                placeholder="Department contains…"
                list="department-suggestions"
                defaultValue={state.department}
                key={state.department}
                onBlur={(e) => setState({ department: e.target.value.trim() })}
                onKeyDown={(e) => {
                  if (e.key === "Enter") setState({ department: (e.target as HTMLInputElement).value.trim() });
                }}
              />
              <datalist id="department-suggestions">
                {departments.map((d) => (
                  <option key={d.value} value={d.value} />
                ))}
              </datalist>
            </div>
            <MultiSelect
              label="Email"
              options={withCounts(VERIFICATION_LABELS, facets.data?.email_statuses)}
              value={state.email_status}
              onChange={(email_status) => setState({ email_status })}
            />
            <MultiSelect
              label="Outreach"
              options={withCounts(OUTREACH_STATUS_LABELS, facets.data?.outreach_statuses)}
              value={state.outreach_status}
              onChange={(outreach_status) => setState({ outreach_status })}
            />
            <MultiSelect
              label="Priority"
              options={optionsFrom(OUTREACH_PRIORITY_LABELS)}
              value={state.outreach_priority}
              onChange={(outreach_priority) => setState({ outreach_priority })}
            />
            <div className="grid grid-cols-2 gap-3">
              <Select aria-label="Minimum relevance" options={MIN_RELEVANCE} value={state.min_relevance} onChange={(e) => setState({ min_relevance: e.target.value })} />
              <Select aria-label="Sort contacts" options={SORT_OPTIONS} value={state.sort} onChange={(e) => setState({ sort: e.target.value })} />
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
            <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
              <Toggle checked={state.top_only} onChange={(top_only) => setState({ top_only })} label="Top-3 only" />
              <Toggle checked={state.has_email} onChange={(has_email) => setState({ has_email })} label="Has email" />
              <Toggle checked={state.follow_up_due} onChange={(follow_up_due) => setState({ follow_up_due })} label="Follow-up due" />
            </div>
            {isFiltered && (
              <Button variant="ghost" size="sm" onClick={reset}>
                Clear all filters
              </Button>
            )}
          </div>
        </div>
      </Card>

      <Card>
        <QueryView query={query} loading={<TableSkeleton rows={8} columns={8} />} errorClassName="m-4">
          {(data) =>
            data.items.length === 0 ? (
              isFiltered ? (
                <EmptyState
                  icon={<SearchX className="size-5" aria-hidden="true" />}
                  title="No contacts match these filters."
                  action={<Button onClick={reset}>Clear filters</Button>}
                />
              ) : (
                <EmptyState
                  icon={<Users className="size-5" aria-hidden="true" />}
                  title="No contacts yet. Contacts are discovered when a company is researched."
                  action={
                    <ButtonLink to="/research" variant="primary">
                      Start research
                    </ButtonLink>
                  }
                />
              )
            ) : (
              <>
                <ContactTable contacts={data.items} sort={state.sort} onSort={(sort) => setState({ sort })} />
                <Pagination
                  page={state.page}
                  pages={data.pages}
                  total={data.total}
                  pageSize={data.page_size}
                  onPageChange={(page) => setState({ page })}
                  noun="contacts"
                />
              </>
            )
          }
        </QueryView>
      </Card>
    </div>
  );
}
