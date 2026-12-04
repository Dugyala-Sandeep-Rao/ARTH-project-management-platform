import { Link } from "react-router-dom";
import { formatDate, isOverdue, STATUSES } from "../utils/format";
import { Avatar, PriorityBadge } from "./ui";

export default function TaskTable({ tasks, onStatusChange, busyIds }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Task</th>
            <th>Status</th>
            <th>Priority</th>
            <th>Assignee</th>
            <th>Due</th>
          </tr>
        </thead>
        <tbody>
          {tasks.map((task) => (
            <tr key={task.id}>
              <td data-label="Task">
                <Link to={`/tasks/${task.id}`} className="table-title">
                  {task.title}
                </Link>
                <span className="table-sub">by {task.creator.name}</span>
              </td>
              <td data-label="Status">
                <select
                  className={`status-select status-${task.status}`}
                  value={task.status}
                  disabled={!task.permissions.update || busyIds.has(task.id)}
                  onChange={(e) => onStatusChange(task, e.target.value)}
                  aria-label={`Status of ${task.title}`}
                  title={task.permissions.update ? "Change status" : "Only the creator or assignee can change this"}
                >
                  {STATUSES.map((s) => (
                    <option key={s.value} value={s.value}>{s.label}</option>
                  ))}
                </select>
              </td>
              <td data-label="Priority">
                <PriorityBadge priority={task.priority} />
              </td>
              <td data-label="Assignee">
                <span className="assignee-cell">
                  <Avatar user={task.assignee} size="sm" />
                  {task.assignee?.name ?? <em className="muted">Unassigned</em>}
                </span>
              </td>
              <td data-label="Due" className={isOverdue(task) ? "overdue" : ""}>
                {formatDate(task.due_date)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
