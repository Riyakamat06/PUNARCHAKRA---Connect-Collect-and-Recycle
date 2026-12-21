import { get, post, setToken, clearSession } from "./api";

export const register = (data) => post("/auth/register", data);

export async function login(email, password) {
  const res = await post("/auth/login", { email, password });
  setToken(res.token);
  localStorage.setItem("user", JSON.stringify(res.user));
  return res.user;
}

// /auth/me returns { user, dealer }. We store res.user and return both.
export async function getCurrentUser() {
  const res = await get("/auth/me");
  localStorage.setItem("user", JSON.stringify(res.user));
  return res; // caller uses res.user and res.dealer
}

export const logout = () => clearSession();

export const mySummary = () => get("/me/summary");