import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import TaskFormModal from "../components/TaskFormModal";
import { Avatar, ConfirmDialog, EmptyState, ErrorState, PageLoader, PriorityBadge, Spinner, StatusBadge } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useQuery } from "../hooks/useQuery";
import { getErrorMessage } from "../services/api";
import { projectsApi, tasksApi } from "../services/endpoints";
import { formatDate, isOverdue, statusLabel, STATUSES, timeAgo } from "../utils/format";
import { missingForCompletion } from "../utils/validation";

export default function TaskDetail() {
  const { taskId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [statusBusy, setStatusBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const fetcher = useCallback(async () => {
    const { data: task } = await tasksApi.get(taskId);
    const { data: members } = await projectsApi.members(task.project_id);
    return { task, members };
  }, [taskId]);
  const { data, error: queryError, reload: load, setData } = useQuery(fetcher);
  const current = data?.task?.id === Number(taskId) ? data : null;
  const task = current?.task ?? null;
  const members = current?.members ?? [];
  const error = current ? null : queryError;
  const setTask = (next) => setData((d) => ({ ...d, task: next }));

  const changeStatus = async (status) => {
    setStatusBusy(true);
    try {
      const { data } = await tasksApi.update(task.id, { status });
      setTask(data);
      toast.success(`Status changed to ${statusLabel(status)}.`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setStatusBusy(false);
    }
  };

  const save = async (payload) => {
    const { data } = await tasksApi.update(task.id, payload);
    setTask(data);
    setEditing(false);
    toast.success("Task updated.");
  };

  const remove = async () => {
    setDeleting(true);
    try {
      await tasksApi.remove(task.id);
      toast.success("Task deleted.");
      navigate(`/projects/${task.project_id}`, { replace: true });
    } catch (err) {
      toast.error(getErrorMessage(err));
      setDeleting(false);
      setConfirmDelete(false);
    }
  };

  if (error) {
    const status = error.response?.status;
    if (status === 403 || status === 404) {
      return (
        <EmptyState
          icon={status === 403 ? "🔒" : "🔎"}
          title={status === 403 ? "You don't have access to this task" : "Task not found"}
          description={getErrorMessage(error)}
          action={<Link to="/projects" className="btn btn-primary">Back to projects</Link>}
        />
      );
    }
    return <ErrorState message={getErrorMessage(error)} onRetry={load} />;
  }
  if (!task) return <PageLoader label="Loading task…" />;

  const missing = missingForCompletion(task);
  const deleteHint = !task.permissions.delete
    ? task.status !== "todo"
      ? "Only tasks in Todo can be deleted."
      : "Only the project owner can delete tasks."
    : null;

  return (
    <div className="page narrow">
      <nav className="breadcrumbs">
        <Link to="/projects">Projects</Link> <span>/</span>
        <Link to={`/projects/${task.project_id}`}>{task.project_name}</Link> <span>/</span>
        <span>Task #{task.id}</span>
      </nav>

      <article className="task-detail">
        <header className="task-detail-head">
          <div>
            <div className="title-row">
              <StatusBadge status={task.status} />
              <PriorityBadge priority={task.priority} />
              {isOverdue(task) && <span className="badge badge-overdue">Overdue</span>}
            </div>
            <h1>{task.title}</h1>
          </div>
          <div className="header-actions">
            {task.permissions.update && (
              <button className="btn btn-secondary" onClick={() => setEditing(true)}>Edit</button>
            )}
            <button className="btn btn-danger-ghost" onClick={() => setConfirmDelete(true)}
              disabled={!task.permissions.delete} title={deleteHint || "Delete task"}>
              Delete
            </button>
          </div>
        </header>

        <div className="task-detail-grid">
          <section className="panel">
            <h3 className="panel-title">Description</h3>
            {task.description ? (
              <p className="description">{task.description}</p>
            ) : (
              <p className="muted">No description yet.</p>
            )}

            <h3 className="panel-title">Status</h3>
            <div className="status-picker" role="group" aria-label="Change status">
              {STATUSES.map((s) => (
                <button
                  key={s.value}
                  className={`status-option status-${s.value} ${task.status === s.value ? "active" : ""}`}
                  disabled={!task.permissions.update || statusBusy || task.status === s.value}
                  onClick={() => changeStatus(s.value)}
                >
                  {s.label}
                </button>
              ))}
              {statusBusy && <Spinner size="sm" />}
            </div>
            {!task.permissions.update && (
              <p className="field-hint">Only the task creator or assignee can update this task.</p>
            )}
            {task.status !== "completed" && missing.length > 0 && (
              <div className="alert alert-info">
                To mark this task as completed it still needs: <strong>{missing.join(", ")}</strong>.
              </div>
            )}
            {deleteHint && <p className="field-hint">{deleteHint}</p>}
          </section>

          <aside className="panel meta-panel">
            <dl>
              <dt>Assignee</dt>
              <dd className="assignee-cell">
                <Avatar user={task.assignee} size="sm" /> {task.assignee?.name ?? <em className="muted">Unassigned</em>}
              </dd>
              <dt>Created by</dt>
              <dd className="assignee-cell"><Avatar user={task.creator} size="sm" /> {task.creator.name}</dd>
              <dt>Due date</dt>
              <dd className={isOverdue(task) ? "overdue" : ""}>{formatDate(task.due_date)}</dd>
              <dt>Created</dt>
              <dd title={new Date(task.created_at).toLocaleString()}>{timeAgo(task.created_at)}</dd>
              <dt>Last updated</dt>
              <dd title={new Date(task.updated_at).toLocaleString()}>{timeAgo(task.updated_at)}</dd>
              {task.completed_at && (
                <>
                  <dt>Completed</dt>
                  <dd>{formatDate(task.completed_at)}</dd>
                </>
              )}
            </dl>
          </aside>
        </div>
      </article>

      {editing && <TaskFormModal task={task} members={members} onClose={() => setEditing(false)} onSubmit={save} />}
      {confirmDelete && (
        <ConfirmDialog title="Delete task?" message={`“${task.title}” will be permanently deleted.`} busy={deleting}
          onConfirm={remove} onCancel={() => setConfirmDelete(false)} />
      )}
    </div>
  );
}
