import { get, post, list } from "./api";

export const reviews = async () => list(await get("/admin/reviews"), "reviews");
// decision: "APPROVE_DEALER_WEIGHT" | "CANCEL_PICKUP"
export const decide = (id, decision, note) => post(`/admin/reviews/${id}`, { decision, note: note || undefined });

export const auditLog = async () => list(await get("/admin/audit"), "log");
export const verifyDealer = (dealerId) => post(`/admin/dealers/${dealerId}/verify`);
