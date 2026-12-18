import api from './api';

// Register a new user
export const registerUser = async (userData) => {
  return await api('/auth/register', {
    method: 'POST',
    body: JSON.stringify(userData),
  });
};

// Login existing user
export const loginUser = async (credentials) => {
  const response = await api('/auth/login', {
    method: 'POST',
    body: JSON.stringify(credentials),
  });

  const token =
    response.access_token ||
    response.token;

  if (token) {
    localStorage.setItem('token', token);
  }

  if (response.user) {
    localStorage.setItem('user', JSON.stringify(response.user));
  }

  return response;
};

// Logout user
export const logoutUser = () => {
  localStorage.removeItem('token');
  localStorage.removeItem('user');
};

// Get logged-in user
export const getCurrentUser = async () => {
  const user = await api('/auth/me');

  localStorage.setItem('user', JSON.stringify(user));

  return user;
};