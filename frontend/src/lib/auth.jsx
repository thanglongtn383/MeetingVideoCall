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
      const result = await api("/auth/register", { method: "POST", body: values });
      if (result.status === "active") saveSession({ access_token: result.access_token, user: result.user });
      return result;
    },
    [saveSession]
  );

  const refreshUser = useCallback(async () => {
    const me = await api("/auth/me");
    setUser(me);
    return me;
  }, []);

  const logout = useCallback(() => {
    const pending = api("/auth/logout", { method: "POST" }).catch(() => null);
    setToken(null);
    setUser(null);
    return pending;
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, logout, refreshUser }),
    [user, loading, login, register, logout, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
