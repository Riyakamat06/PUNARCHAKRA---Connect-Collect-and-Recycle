import api from './api';

// All functions below call the Punarchakra backend through api.js,
// which already adds the backend address and the login token.
// Payload field names must match the backend: open /docs on the
// backend address and check the request body of each endpoint.

const post = (path, body) =>
  api(path, { method: 'POST', body: JSON.stringify(body ?? {}) });

// Create a listing (payload fields: see POST /listings in /docs)
export const createListing = (payload) => post('/listings', payload);

// Ranked top-10 dealers for a listing
export const getRankedDealers = (listingId, profile) => {
  const query = profile ? `?profile=${encodeURIComponent(profile)}` : '';
  return api(`/listings/${listingId}/dealers${query}`);
};

// Send a pickup request to a dealer for a listing
export const sendRequest = (listingId, payload) =>
  post(`/listings/${listingId}/requests`, payload);

// Seller agrees or disagrees with the weight the dealer entered
// (payload fields: see POST /requests/{id}/weight-response in /docs)
export const respondToWeight = (requestId, payload) =>
  post(`/requests/${requestId}/weight-response`, payload);

// Seller cancels or answers a counter-offer
// (use the exact path shown in /docs under /requests/{id}/...)
export const requestAction = (requestId, action, payload) =>
  post(`/requests/${requestId}/${action}`, payload);