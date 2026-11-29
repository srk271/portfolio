import { Mail, Plus, SearchX } from "lucide-react";
import { useThreads } from "@/api/hooks/useOutreach";
import { useSettings } from "@/api/hooks/useSettings";
import { EMAIL_STATUS_LABELS, RELATIONSHIP_LABELS } from "@/api/labels";
import { useUrlState } from "@/lib/useUrlState";
import { MultiSelect } from "@/components/common/MultiSelect";
import { Pagination } from "@/components/common/Pagination";
import { QueryView } from "@/components/common/QueryView";
import { SearchInput } from "@/components/common/SearchInput";
import { GmailConnectPanel } from "@/components/outreach/GmailConnectPanel";
import { LogOutreachForm } from "@/components/outreach/LogOutreachForm";
import { ThreadDetail } from "@/components/outreach/ThreadDetail";
import { ThreadTable } from "@/components/outreach/ThreadTable";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { optionsFrom } from "@/components/ui/Select";
import { TableSkeleton } from "@/components/ui/Skeleton";
import { Toggle } from "@/components/ui/Toggle";

export default function OutreachPage() {
  const settings = useSettings();
  const { state, setState, reset, isFiltered } = useUrlState({
    q: "",
    email_status: [] as string[],
    relationship_status: [] as string[],
    next_action_due: false,
    sort: "-updated_at",
    page: 1,
  });
  // Drawer state lives in the URL too, so "Log outreach" links from a contact page work.
  const panel = useUrlState({ thread: 0, log: false, contact: 0 }, "");
  const query = useThreads({
    q: state.q,
    email_status: state.email_status,
    relationship_status: state.relationship_status,
    next_action_due: state.next_action_due || undefined,
    sort: state.sort,
    page: state.page,
    page_size: 25,
  });
  const logOpen = panel.state.log || panel.state.contact > 0;

  return (
    <div className="space-y-6">
      <GmailConnectPanel gmail={settings.data?.integrations.gmail} />

      <Card>
        <CardHeader
          title="Email outreach tracker"
          description="Manual tracking works now: log emails you send, replies and notes. Follow-up dates are computed for you (+5 days, then +7)."
          icon={<Mail className="size-4" aria-hidden="true" />}
          actions={
            <Button variant="primary" size="sm" icon={<Plus className="size-4" aria-hidden="true" />} onClick={() => panel.setState({ log: true })}>
              Log outreach
            </Button>
          }
        />
        <div className="grid gap-3 border-b border-zinc-200 px-4 py-3 sm:grid-cols-2 sm:px-5 lg:grid-cols-4 dark:border-zinc-800">
          <SearchInput
            label="Search outreach"
            placeholder="Search contact, company, subject or email"
            value={state.q}
            onChange={(q) => setState({ q }, { replace: true })}
          />
          <MultiSelect label="Email status" options={optionsFrom(EMAIL_STATUS_LABELS)} value={state.email_status} onChange={(email_status) => setState({ email_status })} />
          <MultiSelect
            label="Relationship"
            options={optionsFrom(RELATIONSHIP_LABELS)}
            value={state.relationship_status}
            onChange={(relationship_status) => setState({ relationship_status })}
          />
          <div className="flex items-center justify-between gap-3">
            <Toggle checked={state.next_action_due} onChange={(next_action_due) => setState({ next_action_due })} label="Action due" />
            {isFiltered && (
              <Button variant="ghost" size="sm" onClick={reset}>
                Clear
              </Button>
            )}
          </div>
        </div>
        <QueryView query={query} loading={<TableSkeleton rows={5} columns={8} />} errorClassName="m-4">
          {(data) =>
            data.items.length === 0 ? (
              isFiltered ? (
                <EmptyState
                  icon={<SearchX className="size-5" aria-hidden="true" />}
                  title="No outreach matches these filters."
                  action={<Button onClick={reset}>Clear filters</Button>}
                />
              ) : (
                <EmptyState
                  icon={<Mail className="size-5" aria-hidden="true" />}
                  title="No outreach logged yet. Log emails you send manually, or connect Gmail in Phase 4."
                  action={
                    <Button variant="primary" icon={<Plus className="size-4" aria-hidden="true" />} onClick={() => panel.setState({ log: true })}>
                      Log outreach
                    </Button>
                  }
                />
              )
            ) : (
              <>
                <ThreadTable threads={data.items} sort={state.sort} onSort={(sort) => setState({ sort })} onOpen={(thread) => panel.setState({ thread })} />
                <Pagination
                  page={state.page}
                  pages={data.pages}
                  total={data.total}
                  pageSize={data.page_size}
                  onPageChange={(page) => setState({ page })}
                  noun="threads"
                />
              </>
            )
          }
        </QueryView>
      </Card>

      <ThreadDetail threadId={panel.state.thread > 0 ? panel.state.thread : null} onClose={() => panel.setState({ thread: 0 })} />
      <LogOutreachForm
        key={panel.state.contact}
        open={logOpen}
        initialContactId={panel.state.contact > 0 ? panel.state.contact : null}
        onClose={() => panel.setState({ log: false, contact: 0 })}
        onCreated={() => undefined}
      />
    </div>
  );
}
