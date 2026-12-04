import { useState } from "react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { getErrorMessage } from "../services/api";
import { projectsApi } from "../services/endpoints";
import { validateEmail } from "../utils/validation";
import { Avatar, ConfirmDialog, Field, Spinner } from "./ui";

export default function MembersPanel({ project, members, onChange, onLeft }) {
  const { user } = useAuth();
  const toast = useToast();
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);
  const [removing, setRemoving] = useState(null);
  const [busy, setBusy] = useState(false);

  const canAdd = project.permissions.add_member;
  const isOwner = project.owner.id === user.id;

  const handleAdd = async (e) => {
    e.preventDefault();
    const problem = validateEmail(email);
    if (problem) return setError(problem);
    setAdding(true);
    try {
      const { data } = await projectsApi.addMember(project.id, email.trim());
      onChange(data);
      setEmail("");
      setError("");
      toast.success("Member added to the project.");
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAdding(false);
    }
  };

  const confirmRemove = async () => {
    setBusy(true);
    try {
      await projectsApi.removeMember(project.id, removing.user.id);
      if (removing.user.id === user.id) {
        toast.info(`You left “${project.name}”.`);
        onLeft();
        return;
      }
      onChange(members.filter((m) => m.user.id !== removing.user.id));
      toast.success(`${removing.user.name} was removed.`);
    } catch (err) {
      toast.error(getErrorMessage(err));
    } finally {
      setBusy(false);
      setRemoving(null);
    }
  };

  return (
    <div className="panel">
      <h3 className="panel-title">Members · {members.length}</h3>
      {canAdd && (
        <form className="inline-form" onSubmit={handleAdd} noValidate>
          <Field error={error}>
            <input
              type="email"
              placeholder="teammate@company.com"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                setError("");
              }}
              aria-label="Member email"
            />
          </Field>
          <button className="btn btn-primary" disabled={adding}>
            {adding ? <Spinner size="sm" /> : "Add"}
          </button>
        </form>
      )}
      <ul className="member-list">
        {members.map((m) => {
          const canRemove = !m.is_owner && (isOwner || m.user.id === user.id);
          return (
            <li key={m.user.id} className="member-row">
              <Avatar user={m.user} />
              <div className="member-info">
                <strong>
                  {m.user.name}
                  {m.user.id === user.id && <span className="muted"> (you)</span>}
                </strong>
                <span>{m.user.email}</span>
              </div>
              {m.is_owner && <span className="badge badge-owner">Owner</span>}
              {canRemove && (
                <button className="btn btn-ghost btn-sm" onClick={() => setRemoving(m)}>
                  {m.user.id === user.id ? "Leave" : "Remove"}
                </button>
              )}
            </li>
          );
        })}
      </ul>
      {removing && (
        <ConfirmDialog
          title={removing.user.id === user.id ? "Leave project?" : "Remove member?"}
          message={
            removing.user.id === user.id
              ? `You will lose access to “${project.name}”. Open tasks assigned to you will be unassigned.`
              : `${removing.user.name} will lose access to this project. Their open tasks will be unassigned.`
          }
          confirmLabel={removing.user.id === user.id ? "Leave" : "Remove"}
          busy={busy}
          onConfirm={confirmRemove}
          onCancel={() => setRemoving(null)}
        />
      )}
    </div>
  );
}
