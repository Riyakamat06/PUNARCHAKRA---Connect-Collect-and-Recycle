import { get, post, list } from "./api";

export const myRequests = async () => list(await get("/requests"), "requests");
export const dealerInbox = async () => list(await get("/dealer/requests"), "requests");

// Detail adds weight_record, payment, mismatch_review and rating (the list does not have them).
export const getRequest = async (id) => {
  const res = await get(`/requests/${id}`);
  return res.request ?? res;
};

// name: accept | reject | counter | withdraw | cancel | pickup | weight-response | payment | rating
export const action = (id, name, body) => post(`/requests/${id}/${name}`, body);

export const pay = (id, body) => action(id, "payment", body); // {method, reference?}
export const rate = (id, stars, review) => action(id, "rating", { stars, review: review || undefined });

export const messages = async (id) => list(await get(`/requests/${id}/messages`), "messages");
export const sendMessage = (id, text) => post(`/requests/${id}/messages`, { body: text });
export const timeline = async (id) => list(await get(`/requests/${id}/timeline`), "timeline");