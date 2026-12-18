const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

const api = async (endpoint, options = {}) => {
  if (!API_BASE_URL) {
    throw new Error('Backend URL is missing. Check your .env file.');
  }

  const token = localStorage.getItem('token');

  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(
      data?.detail || data?.message || 'API request failed'
    );
  }

  return data;
};

export default api;