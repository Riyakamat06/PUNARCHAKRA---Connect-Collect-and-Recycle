import { api, post, put } from "./api";

// Riya's final names: POST creates (201), PATCH edits, PUT /dealer/rates takes ONE category per call.
export const saveProfile = (body, exists) =>
  exists ? api("/dealer/profile", { method: "PATCH", body }) : post("/dealer/profile", body);

// Returns { success, rates: [...] } with all of the dealer's rates.
export const saveRate = (category, rate) => put("/dealer/rates", { category, rate_per_kg: rate });