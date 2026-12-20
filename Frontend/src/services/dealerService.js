import { put } from "./api";

// CONFIRM THESE TWO PATHS + FIELD NAMES WITH RIYA'S FINAL CHEAT SHEET.
// The orders do not list the dealer profile / rates endpoints, so these are best guesses.
export const saveProfile = (body) => put("/dealer/profile", body);
export const saveRate = (category, rate) => put("/dealer/rates", { category, rate });