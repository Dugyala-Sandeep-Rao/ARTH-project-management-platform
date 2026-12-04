import { useCallback, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import ProjectFormModal from "../components/ProjectFormModal";
import { Avatar, EmptyState, ErrorState, Pagination, Skeleton } from "../components/ui";
import { useToast } from "../context/ToastContext";
import { useDebounce } from "../hooks/useDebounce";
import { useQuery } from "../hooks/useQuery";
import { getErrorMessage } from "../services/api";
import { projectsApi } from "../services/endpoints";
import { timeAgo } from "../utils/format";

const PAGE_SIZE = 9;

export default function Projects() {
  const toast = useToast();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const debouncedSearch = useDebounce(search);
  const showCreate = params.get("new") === "1";

  const fetcher = useCallback(
    () =>
      projectsApi.list({ page, page_size: PAGE_SIZE, search: debouncedSearch || undefined, status: status || undefined }),
    [page, debouncedSearch, status],
  );
  const { data, error, loading, reload } = useQuery(fetcher);
  const items = data?.data ?? [];

  const closeCreate = () => setParams({});

  const handleCreate = async (payload) => {
    const { data } = await projectsApi.create(payload);
    toast.success(`Project “${data.name}” created.`);
    navigate(`/projects/${data.id}`);
  };

  const filtersActive = Boolean(debouncedSearch || status);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <h1>Projects</h1>
          <p className="muted">Projects you own or are a member of.</p>
        </div>
        <button className="btn btn-primary" onClick={() => setParams({ new: "1" })}>
          + New project
        </button>
      </header>

      <div className="toolbar">
        <input
          className="search-input"
          type="search"
          placeholder="Search projects…"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          aria-label="Search projects"
        />
        <select value={status} onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }} aria-label="Filter by status">
          <option value="">All statuses</option>
          <option value="active">Active</option>
          <option value="archived">Archived</option>
        </select>
      </div>

      {error ? (
        <ErrorState message={getErrorMessage(error)} onRetry={reload} />
      ) : loading && !data ? (
        <div className="card-grid">
          {Array.from({ length: 3 }, (_, i) => (
            <div key={i} className="project-card"><Skeleton lines={4} /></div>
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={filtersActive ? "🔍" : "🗂️"}
          title={filtersActive ? "No projects match your filters" : "No projects yet"}
          description={filtersActive ? "Try a different search term or status." : "Create a project and invite your team."}
          action={
            !filtersActive && (
              <button className="btn btn-primary" onClick={() => setParams({ new: "1" })}>Create your first project</button>
            )
          }
        />
      ) : (
        <>
          <div className={`card-grid ${loading ? "is-loading" : ""}`}>
            {items.map((p) => {
              const c = p.task_counts;
              const pct = c.total ? Math.round((c.completed / c.total) * 100) : 0;
              return (
                <Link key={p.id} to={`/projects/${p.id}`} className="project-card">
                  <div className="project-card-head">
                    <h3>{p.name}</h3>
                    <span className={`badge badge-project-${p.status}`}>{p.status === "active" ? "Active" : "Archived"}</span>
                  </div>
                  <p className="project-desc">{p.description || <em className="muted">No description</em>}</p>
                  <div className="project-counts">
                    <span><b>{c.todo}</b> todo</span>
                    <span><b>{c.in_progress}</b> in progress</span>
                    <span><b>{c.completed}</b> done</span>
                  </div>
                  <div className="mini-progress wide"><span style={{ width: `${pct}%` }} /></div>
                  <footer className="project-card-foot">
                    <span className="owner">
                      <Avatar user={p.owner} size="sm" /> {p.owner.name}
                    </span>
                    <span className="muted small">
                      {p.member_count} member{p.member_count === 1 ? "" : "s"} · updated {timeAgo(p.updated_at)}
                    </span>
                  </footer>
                </Link>
              );
            })}
          </div>
          <Pagination meta={data?.meta} onPageChange={setPage} />
        </>
      )}

      {showCreate && <ProjectFormModal onClose={closeCreate} onSubmit={handleCreate} />}
    </div>
  );
}
