import { useState } from "react";
import { getErrorMessage, getFieldErrors } from "../services/api";
import { collectErrors, validateRequired } from "../utils/validation";
import { Field, Modal, Spinner } from "./ui";

/** Create (no `project`) or edit (with `project`) a project. */
export default function ProjectFormModal({ project, onClose, onSubmit }) {
  const editing = Boolean(project);
  const [form, setForm] = useState({
    name: project?.name ?? "",
    description: project?.description ?? "",
    status: project?.status ?? "active",
  });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const update = (field) => (e) => {
    setForm((f) => ({ ...f, [field]: e.target.value }));
    setErrors((errs) => ({ ...errs, [field]: undefined }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const found = collectErrors({
      name: () => validateRequired(form.name, "Project name", { min: 2, max: 150 }),
      description: () => (form.description.length > 5000 ? "Description is too long" : null),
    });
    setErrors(found);
    if (Object.keys(found).length) return;

    setSaving(true);
    setFormError("");
    try {
      const payload = { name: form.name.trim(), description: form.description.trim() || null };
      if (editing) payload.status = form.status;
      await onSubmit(payload);
    } catch (err) {
      setErrors(getFieldErrors(err));
      setFormError(getErrorMessage(err));
      setSaving(false);
    }
  };

  return (
    <Modal
      title={editing ? "Edit project" : "New project"}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn btn-ghost" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button type="submit" form="project-form" className="btn btn-primary" disabled={saving}>
            {saving ? <Spinner size="sm" /> : editing ? "Save changes" : "Create project"}
          </button>
        </>
      }
    >
      <form id="project-form" onSubmit={handleSubmit} noValidate>
        {formError && <div className="alert alert-error">{formError}</div>}
        <Field label="Name" htmlFor="p-name" error={errors.name} required>
          <input id="p-name" value={form.name} onChange={update("name")} maxLength={150} placeholder="e.g. Website redesign" />
        </Field>
        <Field label="Description" htmlFor="p-desc" error={errors.description}>
          <textarea id="p-desc" rows={4} value={form.description} onChange={update("description")}
            placeholder="What is this project about?" />
        </Field>
        {editing && (
          <Field label="Status" htmlFor="p-status">
            <select id="p-status" value={form.status} onChange={update("status")}>
              <option value="active">Active</option>
              <option value="archived">Archived</option>
            </select>
          </Field>
        )}
      </form>
    </Modal>
  );
}
