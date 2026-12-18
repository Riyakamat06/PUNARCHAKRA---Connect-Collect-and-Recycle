import api from './api';

const send = (method, path, body) =>
  api(path, { method, body: JSON.stringify(body ?? {}) });

// Weight mismatch reviews waiting for the administrator
export const getReviews = () => api('/admin/reviews');

// Verify a dealer (needed before a dealer can receive e-waste)
export const verifyDealer = (dealerId, payload) =>
  send('POST', `/admin/dealers/${dealerId}/verify`, payload);

// Change a ranking weight profile (best_price or nearest_trusted)
export const saveWeights = (profile, payload) =>
  send('PUT', `/admin/weights/${profile}`, payload);