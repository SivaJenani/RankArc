import axios from 'axios';
import { DEMO_MODE, demoAdapter } from './demo';

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '',
  ...(DEMO_MODE ? {adapter:demoAdapter} : {}),
});

client.interceptors.request.use((config) => {
  const token = DEMO_MODE ? null : localStorage.getItem('rankly_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = String(error.config?.url || '');
    const isAuthCall = url.includes('/api/auth/login') || url.includes('/api/auth/register');
    if (!DEMO_MODE && error.response?.status === 401 && !isAuthCall) {
      localStorage.removeItem('rankly_token');
      sessionStorage.setItem('rankly_session_expired', '1');
      if (!['/login', '/register'].includes(window.location.pathname)) {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export default client;
