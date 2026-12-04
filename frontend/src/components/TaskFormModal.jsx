import { useState } from "react";
import { getErrorMessage, getFieldErrors } from "../services/api";
import { PRIORITIES, STATUSES } from "../utils/format";
import { collectErrors, missingForCompletion, validateRequired } from "../utils/validation";
import { Field, Modal, Spinner } from "./ui";

/** Create (no `task`) or edit (with `task`) a task. */
export default function TaskFormModal({ task, members, defaultStatus = "todo", onClose, onSubmit }) {
  const editing = Boolean(task);
  const [form, setForm] = useState({
    title: task?.title ?? "",
    description: task?.description ?? "",
    status: task?.status ?? defaultStatus,
    priority: task?.priority ?? "medium",
    assignee_id: task?.assignee?.id ?? "",
    due_date: task?.due_date ?? "",
  });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const update = (field) => (e) => {
    setForm((f) => ({ ...f, [field]: e.target.value }));
    setErrors((errs) => ({ ...errs, [field]: undefined, status: field === "status" ? undefined : errs.status }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const found = collectErrors({
      title: () => validateRequired(form.title, "Title", { max: 200 }),
      status: () => {
        if (form.status !== "completed") return null;
        const missing = missingForCompletion({ ...form, assignee_id: form.assignee_id || null });
        return missing.length ? `To complete this task, add: ${missing.join(", ")}` : null;
      },
    });
    setErrors(found);
    if (Object.keys(found).length) return;

    const payload = {
      title: form.title.trim(),
      description: form.description.trim() || null,
      status: form.status,
      priority: form.priority,
      assignee_id: form.assignee_id ? Number(form.assignee_id) : null,
      due_date: form.due_date || null,
    };

    setSaving(true);
    setFormError("");
    try {
      await onSubmit(payload);
    } catch (err) {
      setErrors(getFieldErrors(err));
      setFormError(getErrorMessage(err));
      setSaving(false);
    }
  };

  return (
    <Modal
      title={editing ? "Edit task" : "New task"}
      onClose={onClose}
      size="lg"
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button type="submit" form="task-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size="sm" /> : editing ? "Save changes" : "Create task"}
          </button>
        </>
      }
    >
      <form id="task-form" onSubmit={handleSubmit} noValidate>
        {formError && <div className="alert alert-error">{formError}</div>}
        <Field label="Title" htmlFor="t-title" error={errors.title} required>
          <input id="t-title" value={form.title} onChange={update("title")} maxLength={200}
            placeholder="What needs to be done?" />
        </Field>
        <Field label="Description" htmlFor="t-desc" error={errors.description}>
          <textarea id="t-desc" rows={4} value={form.description} onChange={update("description")}
            placeholder="Add details, acceptance criteria, links…" />
        </Field>
        <div className="form-grid">
          <Field label="Status" htmlFor="t-status" error={errors.status}>
            <select id="t-status" value={form.status} onChange={update("status")}>
              {STATUSES.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
          </Field>
          <Field label="Priority" htmlFor="t-priority">
            <select id="t-priority" value={form.priority} onChange={update("priority")}>
              {PRIORITIES.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>
          </Field>
          <Field label="Assignee" htmlFor="t-assignee" error={errors.assignee_id}>
            <select id="t-assignee" value={form.assignee_id} onChange={update("assignee_id")}>
              <option value="">Unassigned</option>
              {members.map((m) => (
                <option key={m.user.id} value={m.user.id}>{m.user.name}</option>
              ))}
            </select>
          </Field>
          <Field label="Due date" htmlFor="t-due" error={errors.due_date}>
            <input id="t-due" type="date" value={form.due_date} onChange={update("due_date")} />
          </Field>
        </div>
      </form>
    </Modal>
  );
}
