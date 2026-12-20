export const ROLE_HOME = { SELLER: "/seller", DEALER: "/dealer", ADMIN: "/admin" };
export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]; // 0=Mon .. 6=Sun

export const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
export const label = (s) => cap(String(s || "").toLowerCase().replace(/_/g, " "));
export const rid = (r) => r.request_id ?? r.id;
export const stat = (r) => String(r.status || "").toUpperCase();
export const rupee = (n) =>
  n === null || n === undefined || n === "" || isNaN(Number(n)) ? "-" : `₹${Number(n).toFixed(2)}`;
export const fmtDate = (d) => (d ? new Date(d).toLocaleString() : "");