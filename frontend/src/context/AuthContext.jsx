import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { setSessionExpiredHandler, tokenStore } from "../services/api";
import { authApi } from "../services/endpoints";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => tokenStore.get()?.user ?? null);
  const [checking, setChecking] = useState(() => Boolean(tokenStore.get()));

  const saveSession = useCallback((auth) => {
    tokenStore.set({ access_token: auth.access_token, refresh_token: auth.refresh_token, user: auth.user });
    setUser(auth.user);
  }, []);

  const clearSession = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  // Validate a stored session on first load.
  useEffect(() => {
    setSessionExpiredHandler(() => setUser(null));
    if (!tokenStore.get()) return;
    authApi
      .me()
      .then(({ data }) => {
        const session = tokenStore.get();
        if (session) tokenStore.set({ ...session, user: data });
        setUser(data);
      })
      .catch(() => clearSession())
      .finally(() => setChecking(false));
  }, [clearSession]);

  const login = useCallback(async (credentials) => saveSession((await authApi.login(credentials)).data), [saveSession]);
  const register = useCallback(async (payload) => saveSession((await authApi.register(payload)).data), [saveSession]);

  const logout = useCallback(async () => {
    try {
      await authApi.logout(tokenStore.get()?.refresh_token);
    } catch {
      // Logging out locally is what matters; the token expires anyway.
    }
    clearSession();
  }, [clearSession]);

  const value = useMemo(
    () => ({ user, checking, isAuthenticated: Boolean(user), login, register, logout }),
    [user, checking, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
