const rawBaseUrl = String(import.meta.env.VITE_API_BASE_URL || '').trim();

function getDefaultLocalApiBaseUrl() {
  if (typeof window === 'undefined') {
    return 'http://localhost:8000/api';
  }
  if (import.meta.env.DEV) {
    // H5 dev should use the local Vite proxy so browser requests stay same-origin.
    return '/api';
  }
  const { protocol, hostname } = window.location;
  if (hostname === 'localhost' || hostname === '127.0.0.1') {
    return `${protocol}//${hostname}:8000/api`;
  }
  return 'http://localhost:8000/api';
}

function normalizeBaseUrl() {
  const fallback = getDefaultLocalApiBaseUrl();
  if (!rawBaseUrl) {
    return fallback;
  }
  // Local H5 dev occasionally inherits a stale 8001 env override. Normalize it
  // back to the actual backend port used by this workspace.
  if (/^https?:\/\/(localhost|127\.0\.0\.1):8001\/api\/?$/i.test(rawBaseUrl)) {
    return fallback;
  }
  return rawBaseUrl.replace(/\/$/, '');
}

const normalizedBaseUrl = normalizeBaseUrl();

export const BASE_URL = normalizedBaseUrl;
export default BASE_URL;
