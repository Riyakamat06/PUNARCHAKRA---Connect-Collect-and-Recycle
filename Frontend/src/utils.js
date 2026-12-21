export const ROLE_HOME = { SELLER: "/seller", DEALER: "/dealer", ADMIN: "/admin" };
export const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]; // 0=Mon .. 6=Sun

// Limits from Gate 1 (NFR-09, SF-02, SF-04, SF-05)
export const LIMITS = { PHOTO_MB: 5, MAX_PHOTOS: 3, MAX_WEIGHT: 5000, MAX_KM: 50, DAYS_AHEAD: 7 };

export const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : "");
export const label = (s) => cap(String(s || "").toLowerCase().replace(/_/g, " "));
export const rid = (r) => r.request_id ?? r.id;
export const stat = (r) => String(r.status || "").toUpperCase();
export const rupee = (n) =>
  n === null || n === undefined || n === "" || isNaN(Number(n)) ? "-" : `₹${Number(n).toFixed(2)}`;
export const fmtDate = (d) => (d ? new Date(d).toLocaleString() : "");

// Local calendar day as YYYY-MM-DD, offset by a number of days from today.
export const isoDay = (offset = 0) => {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
};