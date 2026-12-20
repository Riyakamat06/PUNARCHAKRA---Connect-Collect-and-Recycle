import { createContext, useContext, useEffect, useState, useCallback } from "react";
import * as auth from "../services/authService";
import { getToken, clearSession } from "../services/api";

const Ctx = createContext(null);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [dealer, setDealer] = useState(null);
  const [loading, setLoading] = useState(!!getToken());

  const clear = () => {
    clearSession();
    setUser(null);
    setDealer(null);
  };

  // Session restore: runs on every page load / refresh
  const refresh = useCallback(async () => {
    if (!getToken()) {
      setLoading(false);
      return;
    }
    try {
      const res = await auth.getCurrentUser();
      setUser(res.user);
      setDealer(res.dealer || null);
    } catch (e) {
      if (e.status === 401) clear(); // token invalid/expired
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    window.addEventListener("auth-expired", clear);
    return () => window.removeEventListener("auth-expired", clear);
  }, []);

  async function login(email, password) {
    await auth.login(email, password);
    const res = await auth.getCurrentUser();
    setUser(res.user);
    setDealer(res.dealer || null);
    return res.user;
  }

  const logout = () => {
    auth.logout();
    clear();
  };

  return <Ctx.Provider value={{ user, dealer, loading, login, logout, refresh }}>{children}</Ctx.Provider>;
}