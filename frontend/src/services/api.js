import axios from "axios";

/**
 * Axios instance for the ARTH API.
 *
 * - Attaches the access token to every request.
 * - On a 401 caused by an expired access token, transparently refreshes the
 *   token pair once (concurrent requests wait for the same refresh) and retries.
 * - If refreshing fails, clears the session and notifies the AuthContext.
 */

const API_URL = import.meta.env.VITE_API_URL || "/api/v1";
const STORAGE_KEY = "arth.session";

export const tokenStore = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
    } catch {
      return null;
    }
  },
  set(session) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  },
  clear() {
    localStorage.removeItem(STORAGE_KEY);
  },
};

const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
  timeout: 15000,
});

let onSessionExpired = () => {};
export function setSessionExpiredHandler(handler) {
  onSessionExpired = handler;
}

api.interceptors.request.use((config) => {
  const session = tokenStore.get();
  if (session?.access_token && !config.headers.Authorization) {
    config.headers.Authorization = `Bearer ${session.access_token}`;
  }
  return config;
});

let refreshPromise = null;

async function refreshTokens() {
  const session = tokenStore.get();
  if (!session?.refresh_token) throw new Error("No refresh token");
  const { data } = await axios.post(`${API_URL}/auth/refresh`, { refresh_token: session.refresh_token });
  const next = data.data;
  tokenStore.set({ access_token: next.access_token, refresh_token: next.refresh_token, user: next.user });
  return next.access_token;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const code = error.response?.data?.error?.code;
    const isAuthCall = /^\/auth\/(login|register|refresh|logout)/.test(original?.url || "");

    if (error.response?.status === 401 && code === "token_expired" && !original._retry && !isAuthCall) {
      original._retry = true;
      try {
        refreshPromise = refreshPromise || refreshTokens();
        const token = await refreshPromise;
        original.headers.Authorization = `Bearer ${token}`;
        return api(original);
      } catch {
        tokenStore.clear();
        onSessionExpired();
      } finally {
        refreshPromise = null;
      }
    } else if (error.response?.status === 401 && !isAuthCall) {
      tokenStore.clear();
      onSessionExpired();
    }
    return Promise.reject(error);
  },
);

/** Turn any API/network error into a human readable message. */
export function getErrorMessage(error, fallback = "Something went wrong. Please try again.") {
  if (!error) return fallback;
  if (error.code === "ECONNABORTED") return "The server took too long to respond.";
  if (!error.response) return "Cannot reach the server. Check your connection.";
  const apiError = error.response.data?.error;
  if (apiError?.code === "validation_error" && Array.isArray(apiError.details) && apiError.details.length) {
    return apiError.details.map((d) => (d.field ? `${d.field}: ${d.message}` : d.message)).join(" • ");
  }
  return apiError?.message || fallback;
}

/** Map API validation errors onto form fields: { email: "..." } */
export function getFieldErrors(error) {
  const details = error?.response?.data?.error?.details;
  if (!Array.isArray(details)) return {};
  return Object.fromEntries(details.filter((d) => d.field).map((d) => [d.field, d.message.replace(/^Value error, /, "")]));
}

export default api;
