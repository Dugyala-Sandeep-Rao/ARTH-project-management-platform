import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import { Field, Spinner } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { getErrorMessage } from "../services/api";
import { collectErrors, validateEmail } from "../utils/validation";

export default function Login() {
  const { login } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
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
      email: () => validateEmail(form.email),
      password: () => (form.password ? null : "Password is required"),
    });
    setErrors(found);
    if (Object.keys(found).length) return;

    setSubmitting(true);
    setFormError("");
    try {
      await login({ email: form.email.trim(), password: form.password });
      toast.success("Welcome back!");
      navigate(location.state?.from?.pathname || "/dashboard", { replace: true });
    } catch (err) {
      setFormError(getErrorMessage(err));
      setSubmitting(false);
    }
  };

  return (
    <AuthLayout title="Welcome back" subtitle="Sign in to continue to your projects.">
      <form onSubmit={handleSubmit} noValidate className="auth-form">
        {formError && <div className="alert alert-error" role="alert">{formError}</div>}
        <Field label="Email" htmlFor="email" error={errors.email}>
          <input id="email" type="email" autoComplete="email" value={form.email} onChange={update("email")}
            placeholder="you@company.com" />
        </Field>
        <Field label="Password" htmlFor="password" error={errors.password}>
          <input id="password" type="password" autoComplete="current-password" value={form.password}
            onChange={update("password")} placeholder="••••••••" />
        </Field>
        <button className="btn btn-primary btn-block btn-lg" disabled={submitting}>
          {submitting ? <Spinner size="sm" label="Signing in…" /> : "Sign in"}
        </button>
      </form>
      <p className="auth-switch">
        New to ARTH? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  );
}
