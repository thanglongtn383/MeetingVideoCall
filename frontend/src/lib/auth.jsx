import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getToken, setToken } from "./api.js";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!getToken()) {
      setLoading(false);
      return;
    }
    api("/auth/me")
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setLoading(false));
  }, []);

  const saveSession = useCallback((data) => {
    setToken(data.access_token);
    setUser(data.user);
  }, []);

  const login = useCallback(
    async (username, password) => {
      saveSession(await api("/auth/login", { method: "POST", body: { username, password } }));
    },
    [saveSession]
  );

  const register = useCallback(
    async (values) => {
      saveSession(await api("/auth/register", { method: "POST", body: values }));
    },
    [saveSession]
  );

  const logout = useCallback(() => {
    setToken(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, logout }),
    [user, loading, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
