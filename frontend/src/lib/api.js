/**
 * MedGuard AI / SAFE CAP⁺ — Centralized Unified API Client & Environment Resolver
 * ===============================================================================
 * Automatically resolves the correct backend API endpoint across:
 * - Local Vite Development (via Vite dev proxy '/api' -> http://localhost:5000)
 * - Docker / Nginx Container Deployment (via Nginx reverse proxy '/api/' -> backend:5000)
 * - Production HTTPS Cloud Deployments (prevents mixed-content SSL blocks)
 * - Environment Variable Overrides (VITE_API_BASE)
 */

export function isStaticFirebaseHost() {
  if (typeof window === 'undefined') return false;
  const { hostname } = window.location;
  return (
    hostname.endsWith('.web.app') ||
    hostname.endsWith('.firebaseapp.com') ||
    hostname.endsWith('.github.io')
  );
}

/**
 * Demo mode is explicit: `?demo=1` in the URL or `localStorage.mg_demo_mode = '1'`.
 * It forces the on-device edge fallback even when a backend is configured, so
 * the app can be explored safely without touching real patient data.
 */
export function isDemoMode() {
  if (typeof window === 'undefined') return false;
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('demo') === '1';
    const fromStorage = window.localStorage?.getItem('mg_demo_mode') === '1';
    return fromUrl || fromStorage;
  } catch {
    return false;
  }
}

export function hasRemoteBackend() {
  if (isDemoMode()) return false;
  if (typeof window === 'undefined') return true;
  if (import.meta.env?.VITE_API_BASE) return true;
  // Static Firebase Hosting without VITE_API_BASE has no /api backend proxy
  if (isStaticFirebaseHost()) return false;
  return true;
}

export function getApiBase() {
  if (typeof window === 'undefined') return 'http://localhost:5000/api';

  // 1. Explicit environment variable override
  if (import.meta.env?.VITE_API_BASE) {
    return import.meta.env.VITE_API_BASE.replace(/\/+$/, '');
  }

  const { protocol, hostname, port } = window.location;

  // 2. Vite Development Server (ports 5173, 5174, 3000) -> use Vite proxy '/api'
  if (port === '5173' || port === '5174' || port === '3000') {
    return '/api';
  }

  // 3. Running on HTTPS or standard ports (80 / 443) -> use relative '/api'
  if (protocol === 'https:' || port === '' || port === '80' || port === '443') {
    return '/api';
  }

  // 4. Default fallback for bare local connections
  return `http://${hostname}:5000/api`;
}

export const API_BASE = getApiBase();

/**
 * Standardized JSON Fetch Wrapper
 */
export async function apiFetch(endpoint, options = {}) {
  const base = getApiBase();
  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = `${base}${cleanEndpoint}`;

  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {})
  };
  const token = typeof localStorage !== 'undefined' ? localStorage.getItem('access_token') : null;
  if (token && !headers.Authorization) headers.Authorization = `Bearer ${token}`;

  const response = await fetch(url, {
    ...options,
    headers
  });

  return response;
}

export async function apiGet(endpoint, options = {}) {
  const res = await apiFetch(endpoint, { ...options, method: 'GET' });
  if (!res.ok) throw new Error(`API GET ${endpoint} failed: ${res.status}`);
  return res.json();
}

export async function apiPost(endpoint, body = {}, options = {}) {
  const res = await apiFetch(endpoint, {
    ...options,
    method: 'POST',
    body: JSON.stringify(body)
  });
  if (!res.ok) throw new Error(`API POST ${endpoint} failed: ${res.status}`);
  return res.json();
}

export default {
  getApiBase,
  hasRemoteBackend,
  isDemoMode,
  isStaticFirebaseHost,
  API_BASE,
  apiFetch,
  apiGet,
  apiPost
};
