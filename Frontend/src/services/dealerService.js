
import api from './api';

const send = (method, path, body) =>
  api(path, { method, body: JSON.stringify(body ?? {}) });

// Dealer profile (fields: see /dealer/profile in /docs)
export const getDealerProfile = () => api('/dealer/profile');
export const saveDealerProfile = (payload) => send('POST', '/dealer/profile', payload);

// Rates per material (fields: see PUT /dealer/rates in /docs)
export const saveRates = (payload) => send('PUT', '/dealer/rates', payload);

// Requests sent to this dealer
export const getDealerRequests = () => api('/dealer/requests');

// accept, reject, counter, pickup. Use the exact action name from /docs.
export const requestAction = (requestId, action, payload) =>
  send('POST', `/requests/${requestId}/${action}`, payload);