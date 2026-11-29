import { Activity, Download, History, ListPlus } from "lucide-react";
import { useState } from "react";
import { downloadFile } from "@/api/client";
import { useSettings } from "@/api/hooks/useSettings";
import { ActivityLog } from "@/components/automation/ActivityLog";
import { QueueTable } from "@/components/automation/QueueTable";
import { SchedulingPreview } from "@/components/automation/SchedulingPreview";
import { errorMessage } from "@/lib/errors";
import { JobsHistory } from "@/components/research/JobsHistory";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";

function ExportHistoryButton() {
  const [state, setState] = useState<{ loading: boolean; error: string | null }>({ loading: false, error: null });
  return (
    <div className="flex flex-col items-end gap-1">
      <Button
        size="sm"
        loading={state.loading}
        icon={<Download className="size-3.5" aria-hidden="true" />}
        onClick={async () => {
          setState({ loading: true, error: null });
          try {
            await downloadFile("/export/xlsx", "internship-portal.xlsx");
            setState({ loading: false, error: null });
          } catch (error) {
            setState({ loading: false, error: errorMessage(error) });
          }
        }}
      >
        Export (Research History sheet)
      </Button>
      {state.error && (
        <p role="alert" className="max-w-xs text-right text-xs text-red-600 dark:text-red-400">
          {state.error}
        </p>
      )}
    </div>
  );
}

export default function AutomationPage() {
  const settings = useSettings();
  const canResearch = settings.data?.anthropic.configured !== false;
  return (
    <div className="space-y-6">
      <Card>
        <CardHeader
          title="Pending research queue"
          description="Suggested similar companies waiting for your decision"
          icon={<ListPlus className="size-4" aria-hidden="true" />}
        />
        <QueueTable canResearch={canResearch} />
      </Card>

      <div className="grid gap-6 2xl:grid-cols-5">
        <Card className="2xl:col-span-3">
          <CardHeader
            title="Research history"
            description="All jobs, every status"
            icon={<History className="size-4" aria-hidden="true" />}
            actions={<ExportHistoryButton />}
          />
          <JobsHistory prefix="h_" extendedFilters pageSize={15} />
        </Card>
        <Card className="2xl:col-span-2">
          <CardHeader title="Activity log" icon={<Activity className="size-4" aria-hidden="true" />} />
          <ActivityLog />
        </Card>
      </div>

      <SchedulingPreview />
    </div>
  );
}
