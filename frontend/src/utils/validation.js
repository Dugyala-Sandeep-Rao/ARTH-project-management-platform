const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export function validateEmail(value) {
  if (!value?.trim()) return "Email is required";
  if (!EMAIL_RE.test(value.trim())) return "Enter a valid email address";
  return null;
}

export function validatePassword(value) {
  if (!value) return "Password is required";
  if (value.length < 8) return "Password must be at least 8 characters";
  if (!/[A-Za-z]/.test(value) || !/\d/.test(value)) return "Password must contain a letter and a number";
  return null;
}

export function validateRequired(value, label, { min = 1, max } = {}) {
  const text = (value ?? "").trim();
  if (!text) return `${label} is required`;
  if (text.length < min) return `${label} must be at least ${min} characters`;
  if (max && text.length > max) return `${label} must be at most ${max} characters`;
  return null;
}

/** Run a map of validators and return only the failing fields. */
export function collectErrors(validators) {
  return Object.fromEntries(
    Object.entries(validators)
      .map(([field, check]) => [field, check()])
      .filter(([, message]) => Boolean(message)),
  );
}

/** Mirror of the backend task:complete policy, used to give early feedback. */
export function missingForCompletion(task) {
  const missing = [];
  if (!task.assignee_id && !task.assignee) missing.push("assignee");
  if (!task.title?.trim()) missing.push("title");
  if (!task.description?.trim()) missing.push("description");
  if (!task.priority) missing.push("priority");
  if (!task.due_date) missing.push("due date");
  return missing;
}
