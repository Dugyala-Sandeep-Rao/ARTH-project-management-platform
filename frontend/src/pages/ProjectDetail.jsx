import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import ActivityFeed from "../components/ActivityFeed";
import KanbanBoard from "../components/KanbanBoard";
import MembersPanel from "../components/MembersPanel";
import ProjectFormModal from "../components/ProjectFormModal";
import TaskFormModal from "../components/TaskFormModal";
import TaskTable from "../components/TaskTable";
import { ConfirmDialog, EmptyState, ErrorState, PageLoader, Pagination, Skeleton, Spinner } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useDebounce } from "../hooks/useDebounce";
import { useQuery } from "../hooks/useQuery";
import { getErrorMessage } from "../services/api";
import { projectsApi, tasksApi } from "../services/endpoints";
import { PRIORITIES, statusLabel, STATUSES } from "../utils/format";

const LIST_PAGE_SIZE = 10;
const BOARD_LIMIT = 100;

export default function ProjectDetail() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [tab, setTab] = useState("tasks");
  const [view, setView] = useState(() => localStorage.getItem("arth.view") || "board");
  const [filters, setFilters] = useState({ search: "", status: "", priority: "", sort_by: "created_at", order: "desc" });
  const [page, setPage] = useState(1);
  const [busyIds, setBusyIds] = useState(() => new Set());

  const [taskModal, setTaskModal] = useState(null); // { status } when open
  const [editingProject, setEditingProject] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const debouncedSearch = useDebounce(filters.search);

  // ------------------------------------------------------------ loading
  const projectFetcher = useCallback(
    () =>
      Promise.all([projectsApi.get(projectId), projectsApi.members(projectId)]).then(([p, m]) => ({
        project: p.data,
        members: m.data,
      })),
    [projectId],
  );
  const projectQuery = useQuery(projectFetcher);
  const loadProject = projectQuery.reload;
  const setProjectData = projectQuery.setData;
  const current = projectQuery.data?.project?.id === Number(projectId) ? projectQuery.data : null;
  const project = current?.project ?? null;
  const members = current?.members ?? [];
  const loadError = current ? null : projectQuery.error;
  const setProject = (next) => setProjectData((d) => ({ ...d, project: next }));
  const setMembers = (next) => setProjectData((d) => ({ ...d, members: next }));

  const tasksFetcher = useCallback(() => {
    const isBoard = view === "board";
    return tasksApi.list(projectId, {
      page: isBoard ? 1 : page,
      page_size: isBoard ? BOARD_LIMIT : LIST_PAGE_SIZE,
      search: debouncedSearch || undefined,
      priority: filters.priority || undefined,
      status: !isBoard && filters.status ? filters.status : undefined,
      sort_by: isBoard ? "priority" : filters.sort_by,
      order: isBoard ? "desc" : filters.order,
    });
  }, [projectId, view, page, debouncedSearch, filters.priority, filters.status, filters.sort_by, filters.order]);
  const tasksQuery = useQuery(tasksFetcher);
  const loadTasks = tasksQuery.reload;
  const setTaskPage = tasksQuery.setData;
  const tasks = {
    loading: tasksQuery.loading,
    error: tasksQuery.error ? getErrorMessage(tasksQuery.error) : "",
    items: tasksQuery.data?.data ?? [],
    meta: tasksQuery.data?.meta ?? null,
  };
  const replaceItems = (fn) => setTaskPage((d) => (d ? { ...d, data: fn(d.data) } : d));

  const refreshAll = () => {
    loadProject();
    loadTasks();
  };

  // ------------------------------------------------------------ actions
  const setFilter = (key) => (e) => {
    setFilters((f) => ({ ...f, [key]: e.target.value }));
    setPage(1);
  };

  const switchView = (next) => {
    setView(next);
    setPage(1);
    localStorage.setItem("arth.view", next);
  };

  const changeStatus = async (task, status) => {
    const previous = tasks.items;
    replaceItems((items) => items.map((x) => (x.id === task.id ? { ...x, status } : x)));
    setBusyIds((s) => new Set(s).add(task.id));
    try {
      const { data } = await tasksApi.update(task.id, { status });
      replaceItems((items) => items.map((x) => (x.id === task.id ? data : x)));
      toast.success(`“${task.title}” moved to ${statusLabel(status)}.`);
      loadProject();
    } catch (err) {
      replaceItems(() => previous);
      toast.error(getErrorMessage(err));
    } finally {
      setBusyIds((s) => {
        const next = new Set(s);
        next.delete(task.id);
        return next;
      });
    }
  };

  const createTask = async (payload) => {
    await tasksApi.create(project.id, payload);
    toast.success("Task created.");
    setTaskModal(null);
    refreshAll();
  };

  const saveProject = async (payload) => {
    const { data } = await projectsApi.update(project.id, payload);
    setProject(data);
    setEditingProject(false);
    toast.success("Project updated.");
  };

  const deleteProject = async () => {
    setDeleting(true);
    try {
      await projectsApi.remove(project.id);
      toast.success(`Project “${project.name}” deleted.`);
      navigate("/projects", { replace: true });
    } catch (err) {
      toast.error(getErrorMessage(err));
      setDeleting(false);
      setConfirmDelete(false);
    }
  };

  // ------------------------------------------------------------ render
  if (loadError) {
    const status = loadError.response?.status;
    if (status === 403 || status === 404) {
      return (
        <EmptyState
          icon={status === 403 ? "🔒" : "🔎"}
          title={status === 403 ? "You don't have access to this project" : "Project not found"}
          description={getErrorMessage(loadError)}
          action={<Link to="/projects" className="btn btn-primary">Back to projects</Link>}
        />
      );
    }
    return <ErrorState message={getErrorMessage(loadError)} onRetry={loadProject} />;
  }
  if (!project) return <PageLoader label="Loading project…" />;

  const counts = project.task_counts;
  const pct = counts.total ? Math.round((counts.completed / counts.total) * 100) : 0;
  const filtersActive = Boolean(debouncedSearch || filters.priority || (view === "list" && filters.status));

  return (
    <div className="page">
      <nav className="breadcrumbs">
        <Link to="/projects">Projects</Link> <span>/</span> <span>{project.name}</span>
      </nav>

      <header className="page-header project-header">
        <div>
          <div className="title-row">
            <h1>{project.name}</h1>
            <span className={`badge badge-project-${project.status}`}>
              {project.status === "active" ? "Active" : "Archived"}
            </span>
          </div>
          <p className="muted">{project.description || "No description provided."}</p>
          <div className="project-stats-inline">
            <span><b>{counts.total}</b> tasks</span>
            <span><b>{counts.todo}</b> todo</span>
            <span><b>{counts.in_progress}</b> in progress</span>
            <span><b>{counts.completed}</b> completed</span>
            <span className="mini-progress"><span style={{ width: `${pct}%` }} /></span>
            <span>{pct}%</span>
          </div>
        </div>
        <div className="header-actions">
          {project.permissions.update && (
            <button className="btn btn-secondary" onClick={() => setEditingProject(true)}>Edit</button>
          )}
          {project.permissions.delete && (
            <button className="btn btn-danger-ghost" onClick={() => setConfirmDelete(true)}>Delete</button>
          )}
          {project.permissions.create_task && (
            <button className="btn btn-primary" onClick={() => setTaskModal({ status: "todo" })}>+ New task</button>
          )}
        </div>
      </header>

      <div className="tabs" role="tablist">
        {[
          ["tasks", `Tasks (${counts.total})`],
          ["members", `Members (${members.length})`],
          ["activity", "Activity"],
        ].map(([key, label]) => (
          <button key={key} role="tab" aria-selected={tab === key} className={`tab ${tab === key ? "active" : ""}`}
            onClick={() => setTab(key)}>
            {label}
          </button>
        ))}
      </div>

      {tab === "tasks" && (
        <>
          <div className="toolbar">
            <input className="search-input" type="search" placeholder="Search tasks…" value={filters.search}
              onChange={setFilter("search")} aria-label="Search tasks" />
            {view === "list" && (
              <select value={filters.status} onChange={setFilter("status")} aria-label="Filter by status">
                <option value="">All statuses</option>
                {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
              </select>
            )}
            <select value={filters.priority} onChange={setFilter("priority")} aria-label="Filter by priority">
              <option value="">All priorities</option>
              {PRIORITIES.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
            </select>
            {view === "list" && (
              <select
                value={`${filters.sort_by}:${filters.order}`}
                onChange={(e) => {
                  const [sort_by, order] = e.target.value.split(":");
                  setFilters((f) => ({ ...f, sort_by, order }));
                }}
                aria-label="Sort tasks"
              >
                <option value="created_at:desc">Newest first</option>
                <option value="created_at:asc">Oldest first</option>
                <option value="due_date:asc">Due date</option>
                <option value="priority:desc">Priority</option>
                <option value="title:asc">Title A–Z</option>
              </select>
            )}
            <span className="spacer" />
            {tasks.loading && <Spinner size="sm" />}
            <div className="segmented" role="group" aria-label="View">
              <button className={view === "board" ? "active" : ""} onClick={() => switchView("board")}>Board</button>
              <button className={view === "list" ? "active" : ""} onClick={() => switchView("list")}>List</button>
            </div>
          </div>

          {tasks.error ? (
            <ErrorState message={tasks.error} onRetry={loadTasks} />
          ) : tasks.loading && !tasks.items.length ? (
            <Skeleton lines={6} />
          ) : !tasks.items.length && (filtersActive || view === "list") ? (
            <EmptyState
              icon={filtersActive ? "🔍" : "📝"}
              title={filtersActive ? "No tasks match your filters" : "No tasks yet"}
              description={filtersActive ? "Try clearing the search or filters." : "Create the first task for this project."}
              action={
                !filtersActive && project.permissions.create_task && (
                  <button className="btn btn-primary" onClick={() => setTaskModal({ status: "todo" })}>Create task</button>
                )
              }
            />
          ) : view === "board" ? (
            <>
              <KanbanBoard tasks={tasks.items} onMove={changeStatus} busyIds={busyIds}
                canCreate={project.permissions.create_task} onAdd={(status) => setTaskModal({ status })} />
              {tasks.meta?.total > BOARD_LIMIT && (
                <p className="muted small">
                  Showing {BOARD_LIMIT} of {tasks.meta.total} tasks — use search or the list view to see the rest.
                </p>
              )}
            </>
          ) : (
            <>
              <TaskTable tasks={tasks.items} onStatusChange={changeStatus} busyIds={busyIds} />
              <Pagination meta={tasks.meta} onPageChange={setPage} />
            </>
          )}
        </>
      )}

      {tab === "members" && (
        <MembersPanel project={project} members={members} onChange={(m) => { setMembers(m); loadProject(); }}
          onLeft={() => navigate("/projects", { replace: true })} />
      )}

      {tab === "activity" && (
        <div className="panel">
          <h3 className="panel-title">Activity timeline</h3>
          <ActivityFeed projectId={project.id} />
        </div>
      )}

      {taskModal && (
        <TaskFormModal members={members} defaultStatus={taskModal.status} onClose={() => setTaskModal(null)}
          onSubmit={createTask} />
      )}
      {editingProject && (
        <ProjectFormModal project={project} onClose={() => setEditingProject(false)} onSubmit={saveProject} />
      )}
      {confirmDelete && (
        <ConfirmDialog
          title="Delete project?"
          message={`“${project.name}” and all of its ${counts.total} tasks will be permanently deleted.`}
          busy={deleting}
          onConfirm={deleteProject}
          onCancel={() => setConfirmDelete(false)}
        />
      )}
    </div>
  );
}
