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

  async function login(email, password, expectedRole) {
    const u = await auth.login(email, password); // user from the login response
    if (expectedRole && u.role !== expectedRole) {
      auth.logout(); // wrong user type selected on the login page
      const nice = (r) => r.charAt(0) + r.slice(1).toLowerCase();
      throw new Error(`This is a ${nice(u.role)} account. Select "${nice(u.role)}" to log in.`);
    }
    setUser(u);
    try {
      const res = await auth.getCurrentUser(); // adds dealer profile info
      setUser(res.user);
      setDealer(res.dealer || null);
    } catch {
      /* keep the user from the login response */
    }
    return u;
  }

  const logout = () => {
    auth.logout();
    clear();
  };

  return <Ctx.Provider value={{ user, dealer, loading, login, logout, refresh }}>{children}</Ctx.Provider>;
}