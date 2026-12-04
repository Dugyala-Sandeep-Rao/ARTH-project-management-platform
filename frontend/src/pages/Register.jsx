import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import { Field, Spinner } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { getErrorMessage, getFieldErrors } from "../services/api";
import { collectErrors, validateEmail, validatePassword, validateRequired } from "../utils/validation";

export default function Register() {
  const { register } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const update = (field) => (e) => {
    setForm((f) => ({ ...f, [field]: e.target.value }));
    setErrors((errs) => ({ ...errs, [field]: undefined }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const found = collectErrors({
      name: () => validateRequired(form.name, "Name", { min: 2, max: 100 }),
      email: () => validateEmail(form.email),
      password: () => validatePassword(form.password),
      confirm: () => (form.confirm !== form.password ? "Passwords do not match" : null),
    });
    setErrors(found);
    if (Object.keys(found).length) return;

    setSubmitting(true);
    setFormError("");
    try {
      await register({ name: form.name.trim(), email: form.email.trim(), password: form.password });
      toast.success("Account created — welcome to ARTH!");
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setErrors(getFieldErrors(err));
      setFormError(getErrorMessage(err));
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout title="Create your account" subtitle="Start organising projects with your team.">
      <form onSubmit={handleSubmit} noValidate className="auth-form">
        {formError && <div className="alert alert-error" role="alert">{formError}</div>}
        <Field label="Full name" htmlFor="name" error={errors.name}>
          <input id="name" autoComplete="name" value={form.name} onChange={update("name")} placeholder="Ada Lovelace" />
        </Field>
        <Field label="Email" htmlFor="email" error={errors.email}>
          <input id="email" type="email" autoComplete="email" value={form.email} onChange={update("email")}
            placeholder="you@company.com" />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password}
          hint="At least 8 characters, including a letter and a number.">
          <input id="password" type="password" autoComplete="new-password" value={form.password}
            onChange={update("password")} />
        </Field>
        <Field label="Confirm password" htmlFor="confirm" error={errors.confirm}>
          <input id="confirm" type="password" autoComplete="new-password" value={form.confirm}
            onChange={update("confirm")} />
        </Field>
        <button className="btn btn-primary btn-block btn-lg" disabled={submitting}>
          {submitting ? <Spinner size="sm" label="Creating account…" /> : "Create account"}
        </button>
      </form>
      <p className="auth-switch">
        Already have an account? <Link to="/login">Sign in</Link>
      </p>
    </AuthLayout>
  );
}
