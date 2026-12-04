import { useState } from "react";
import { Link } from "react-router-dom";
import { formatDate, isOverdue, STATUSES } from "../utils/format";
import { Avatar, PriorityBadge } from "./ui";

/**
 * Drag-and-drop board (native HTML5 DnD, no extra dependency).
 * Cards the user may not update (task:update policy) are not draggable.
 */
export default function KanbanBoard({ tasks, onMove, onAdd, canCreate, busyIds }) {
  const [dragging, setDragging] = useState(null);
  const [overColumn, setOverColumn] = useState(null);

  const handleDrop = (status) => (e) => {
    e.preventDefault();
    setOverColumn(null);
    const id = Number(e.dataTransfer.getData("text/plain"));
    const task = tasks.find((t) => t.id === id);
    setDragging(null);
    if (task && task.status !== status) onMove(task, status);
  };

  return (
    <div className="board">
      {STATUSES.map((column) => {
        const columnTasks = tasks.filter((t) => t.status === column.value);
        return (
          <section
            key={column.value}
            className={`board-column column-${column.value} ${overColumn === column.value ? "drag-over" : ""}`}
            onDragOver={(e) => {
              if (!dragging) return;
              e.preventDefault();
              e.dataTransfer.dropEffect = "move";
              setOverColumn(column.value);
            }}
            onDragLeave={(e) => {
              if (!e.currentTarget.contains(e.relatedTarget)) setOverColumn(null);
            }}
            onDrop={handleDrop(column.value)}
            aria-label={`${column.label} column`}
          >
            <header className="column-header">
              <span className={`column-dot dot-${column.value}`} />
              <h3>{column.label}</h3>
              <span className="column-count">{columnTasks.length}</span>
              {canCreate && (
                <button className="icon-btn icon-btn-sm" onClick={() => onAdd(column.value)}
                  aria-label={`Add task to ${column.label}`} title="Add task">
                  +
                </button>
              )}
            </header>
            <div className="column-body">
              {columnTasks.length === 0 && <div className="column-empty">Drop tasks here</div>}
              {columnTasks.map((task) => {
                const draggable = task.permissions.update && !busyIds.has(task.id);
                return (
                  <article
                    key={task.id}
                    className={`task-card ${dragging === task.id ? "is-dragging" : ""} ${busyIds.has(task.id) ? "is-busy" : ""} ${draggable ? "" : "locked"}`}
                    draggable={draggable}
                    onDragStart={(e) => {
                      e.dataTransfer.setData("text/plain", String(task.id));
                      e.dataTransfer.effectAllowed = "move";
                      setDragging(task.id);
                    }}
                    onDragEnd={() => {
                      setDragging(null);
                      setOverColumn(null);
                    }}
                    title={draggable ? "Drag to change status" : "Only the creator or assignee can move this task"}
                  >
                    <Link to={`/tasks/${task.id}`} className="task-card-title">
                      {task.title}
                    </Link>
                    {task.description && <p className="task-card-desc">{task.description}</p>}
                    <footer className="task-card-meta">
                      <PriorityBadge priority={task.priority} />
                      {task.due_date && (
                        <span className={`due ${isOverdue(task) ? "overdue" : ""}`}>📅 {formatDate(task.due_date)}</span>
                      )}
                      <span className="spacer" />
                      <Avatar user={task.assignee} size="sm" />
                    </footer>
                  </article>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
}
