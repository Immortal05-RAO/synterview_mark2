import axios from 'axios';

const rawBaseUrl = import.meta.env.VITE_API_URL || 'http://127.0.0.1:5000';
const cleanBaseUrl = rawBaseUrl.replace(/\/+$/, '');
const API_BASE_URL = cleanBaseUrl.endsWith('/api') ? cleanBaseUrl : `${cleanBaseUrl}/api`;

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// There are no accounts: a random ID, made once per browser, keeps its interviews separate from everyone else's
const CLIENT_ID_KEY = 'synterview_client_id';

const clientId = () => {
  let id = localStorage.getItem(CLIENT_ID_KEY);
  if (!id) {
    // getRandomValues also works over plain http, where randomUUID is unavailable
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (byte) => byte.toString(16).padStart(2, '0')).join('');
    localStorage.setItem(CLIENT_ID_KEY, id);
  }
  return id;
};

apiClient.interceptors.request.use((config) => {
  config.headers['X-Client-Id'] = clientId();
  return config;
});
