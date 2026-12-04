import { useCallback, useState } from "react";
import { useQuery } from "../hooks/useQuery";
import { getErrorMessage } from "../services/api";
import { projectsApi } from "../services/endpoints";
import { priorityLabel, statusLabel, timeAgo } from "../utils/format";
import { Avatar, EmptyState, ErrorState, Pagination, Skeleton } from "./ui";

const FIELD_LABELS = { assignee_id: "assignee", due_date: "due date" };

function describe(entry) {
  const d = entry.details || {};
  switch (entry.action) {
    case "project_created":
      return <>created the project</>;
    case "project_updated":
      return <>updated project {Object.keys(d.changes || {}).join(", ")}</>;
    case "member_added":
      return <>added <strong>{d.user_name}</strong> to the project</>;
    case "member_removed":
      return <>removed <strong>{d.user_name}</strong> from the project</>;
    case "task_created":
      return <>created task <strong>{d.title}</strong></>;
    case "task_deleted":
      return <>deleted task <strong>{d.title}</strong></>;
    case "task_status_changed": {
      const c = d.changes?.status || {};
      return (
        <>moved <strong>{d.title}</strong> from {statusLabel(c.from)} to <strong>{statusLabel(c.to)}</strong></>
      );
    }
    case "task_updated": {
      const parts = Object.entries(d.changes || {}).map(([field, c]) => {
        if (field === "status") return `status → ${statusLabel(c.to)}`;
        if (field === "priority") return `priority → ${priorityLabel(c.to)}`;
        return FIELD_LABELS[field] ?? field;
      });
      return <>updated <strong>{d.title}</strong> ({parts.join(", ")})</>;
    }
    default:
      return entry.action;
  }
}

export default function ActivityFeed({ projectId }) {
  const [page, setPage] = useState(1);
  const fetcher = useCallback(() => projectsApi.activity(projectId, { page, page_size: 15 }), [projectId, page]);
  const { data, error, loading, reload } = useQuery(fetcher);

  if (loading && !data) return <Skeleton lines={5} />;
  if (error) return <ErrorState message={getErrorMessage(error)} onRetry={reload} />;
  if (!data.data.length) return <EmptyState icon="🕘" title="No activity yet" />;

  return (
    <div>
      <ol className="timeline">
        {data.data.map((entry) => (
          <li key={entry.id} className="timeline-item">
            <Avatar user={entry.actor} size="sm" />
            <div>
              <p>
                <strong>{entry.actor?.name ?? "Someone"}</strong> {describe(entry)}
              </p>
              <time dateTime={entry.created_at} title={new Date(entry.created_at).toLocaleString()}>
                {timeAgo(entry.created_at)}
              </time>
            </div>
          </li>
        ))}
      </ol>
      <Pagination meta={data.meta} onPageChange={setPage} />
    </div>
  );
}
