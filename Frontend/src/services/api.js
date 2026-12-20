const BASE = (import.meta.env.VITE_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");

export const getToken = () => localStorage.getItem("token");
export const setToken = (t) => localStorage.setItem("token", t);
export const clearSession = () => {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
};
export const fileUrl = (path) => `${BASE}${path}`; // e.g. fileUrl("/uploads/x.png")

// Pull an array out of a response like { success, listings: [...] } (or a bare array)
export const list = (res, key) => (Array.isArray(res) ? res : res?.[key] || res?.data || []);

export async function api(path, { method = "GET", body, isForm = false } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !isForm) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw Object.assign(new Error("Cannot reach the server. Is the backend running?"), { status: 0 });
  }

  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty or non-JSON body */
  }

  if (!res.ok || (data && data.success === false)) {
    if (res.status === 401) window.dispatchEvent(new Event("auth-expired"));
    const err = new Error(data?.message || `Request failed (${res.status})`);
    err.status = res.status;
    err.code = data?.code;
    err.details = data?.details;
    throw err;
  }
  return data;
}

export const get = (p) => api(p);
export const post = (p, body) => api(p, { method: "POST", body: body ?? {} });
export const put = (p, body) => api(p, { method: "PUT", body });
export const upload = (file) => {
  const fd = new FormData();
  fd.append("file", file); // field name must be "file"
  return api("/uploads", { method: "POST", body: fd, isForm: true });
};