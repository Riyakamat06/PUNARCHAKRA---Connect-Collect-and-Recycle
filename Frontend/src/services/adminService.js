import { get, post, list } from "./api";

export const reviews = async () => list(await get("/admin/reviews"), "reviews");
// decision: "APPROVE_DEALER_WEIGHT" | "CANCEL_PICKUP"
export const decide = (id, decision, note) => post(`/admin/reviews/${id}`, { decision, note: note || undefined });

// !!! CONFIRM THIS PATH WITH RIYA: audit log endpoint is not in the cheat sheet I received. !!!
export const auditLog = async () => {
  const res = await get("/admin/audit-log");
  if (Array.isArray(res)) return res;
  return res.entries ?? res.logs ?? res.audit_log ?? res.audit ?? res.data ?? [];
};