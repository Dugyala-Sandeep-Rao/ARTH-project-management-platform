import { useCallback } from "react";
import { Link } from "react-router-dom";
import { EmptyState, ErrorState, PriorityBadge, Skeleton, StatusBadge } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useQuery } from "../hooks/useQuery";
import { getErrorMessage } from "../services/api";
import { dashboardApi, projectsApi } from "../services/endpoints";
import { formatDate, isOverdue } from "../utils/format";

const STAT_CARDS = [
  { key: "total_projects", label: "Total Projects", icon: "▤", tone: "indigo" },
  { key: "active_projects", label: "Active Projects", icon: "⚡", tone: "violet" },
  { key: "total_tasks", label: "Total Tasks", icon: "☰", tone: "slate" },
  { key: "completed_tasks", label: "Completed Tasks", icon: "✓", tone: "green" },
  { key: "pending_tasks", label: "Pending Tasks", icon: "⏳", tone: "amber" },
];

export default function Dashboard() {
  const { user } = useAuth();
  const fetcher = useCallback(
    () =>
      Promise.all([dashboardApi.get(), projectsApi.list({ page_size: 5 })]).then(([dash, projects]) => ({
        dashboard: dash.data,
        projects: projects.data,
      })),
    [],
  );
  const { data, error, loading: fetching, reload } = useQuery(fetcher);
  const loading = fetching && !data;

  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";

  if (error && !data) return <ErrorState message={getErrorMessage(error)} onRetry={reload} />;

  const stats = data?.dashboard.stats;

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>
            {greeting}, {user.name.split(" ")[0]} 👋
          </h1>
          <p className="muted">Here is what is happening across your projects.</p>
        </div>
        <Link to="/projects" className="btn btn-primary">
          View projects
        </Link>
      </header>

      <section className="stats-grid" aria-label="Statistics">
        {STAT_CARDS.map((card) => (
          <div key={card.key} className={`stat-card tone-${card.tone}`}>
            <span className="stat-icon" aria-hidden="true">{card.icon}</span>
            <div>
              <span className="stat-label">{card.label}</span>
              <strong className="stat-value">{loading ? "–" : stats[card.key]}</strong>
            </div>
          </div>
        ))}
      </section>

      {stats && (
        <section className="progress-card">
          <div className="progress-head">
            <strong>Overall completion</strong>
            <span>{stats.completion_rate}%</span>
          </div>
          <div className="progress-bar" role="progressbar" aria-valuenow={stats.completion_rate} aria-valuemin={0}
            aria-valuemax={100}>
            <span style={{ width: `${stats.completion_rate}%` }} />
          </div>
          <div className="progress-legend">
            <span>🔵 {stats.in_progress_tasks} in progress</span>
            <span className={stats.overdue_tasks ? "overdue" : ""}>⏰ {stats.overdue_tasks} overdue</span>
            <span>👤 {stats.my_open_tasks} assigned to you</span>
          </div>
        </section>
      )}

      <div className="two-col">
        <section className="panel">
          <div className="panel-head">
            <h3 className="panel-title">My open tasks</h3>
          </div>
          {loading ? (
            <Skeleton lines={4} />
          ) : data.dashboard.my_tasks.length === 0 ? (
            <EmptyState icon="🎉" title="Nothing assigned to you" description="Tasks assigned to you will show up here." />
          ) : (
            <ul className="list">
              {data.dashboard.my_tasks.map((task) => (
                <li key={task.id} className="list-row">
                  <div className="list-main">
                    <Link to={`/tasks/${task.id}`} className="list-title">{task.title}</Link>
                    <span className="list-sub">{task.project_name}</span>
                  </div>
                  <PriorityBadge priority={task.priority} />
                  <StatusBadge status={task.status} />
                  <span className={`due ${isOverdue(task) ? "overdue" : ""}`}>{formatDate(task.due_date)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="panel">
          <div className="panel-head">
            <h3 className="panel-title">Recent projects</h3>
            <Link to="/projects" className="link">See all</Link>
          </div>
          {loading ? (
            <Skeleton lines={4} />
          ) : data.projects.length === 0 ? (
            <EmptyState
              icon="🗂️"
              title="No projects yet"
              description="Create your first project to get started."
              action={<Link to="/projects?new=1" className="btn btn-primary">Create project</Link>}
            />
          ) : (
            <ul className="list">
              {data.projects.map((p) => {
                const pct = p.task_counts.total ? Math.round((p.task_counts.completed / p.task_counts.total) * 100) : 0;
                return (
                  <li key={p.id} className="list-row">
                    <div className="list-main">
                      <Link to={`/projects/${p.id}`} className="list-title">{p.name}</Link>
                      <span className="list-sub">
                        {p.task_counts.total} task{p.task_counts.total === 1 ? "" : "s"} · {p.member_count} member
                        {p.member_count === 1 ? "" : "s"}
                      </span>
                    </div>
                    <div className="mini-progress" title={`${pct}% complete`}>
                      <span style={{ width: `${pct}%` }} />
                    </div>
                    <span className="muted small">{pct}%</span>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
