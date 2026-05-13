import { BASE_URL } from '@/config/api.js';
import { navigateToLogin } from './navigation';

const ACCESS_TOKEN_KEY = 'storefront_access_token';
const REFRESH_TOKEN_KEY = 'storefront_refresh_token';
const VISITOR_KEY = 'storefront_visitor_id';
type RequestMethod = UniApp.RequestOptions['method'] | 'PATCH';
type RequestPayload = object | unknown[];

function createAbortError() {
  return new Error('Request aborted');
}

function isAbortedErrMsg(errMsg?: string | null) {
  return typeof errMsg === 'string' && /abort/i.test(errMsg);
}

export const API_BASE_URL = BASE_URL.replace(/\/$/, '');
export const DEFAULT_IMAGE_PLACEHOLDER =
  "data:image/svg+xml;utf8," +
  encodeURIComponent(
    `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="600" viewBox="0 0 600 600">
      <rect width="600" height="600" fill="#f5f5f5" />
      <rect x="180" y="170" width="240" height="180" rx="20" fill="#e5e7eb" />
      <circle cx="240" cy="235" r="24" fill="#cbd5e1" />
      <path d="M180 340l80-78 62 60 40-38 58 56v10H180z" fill="#cbd5e1" />
      <text x="300" y="420" text-anchor="middle" font-family="Arial, sans-serif" font-size="28" fill="#94a3b8">No Image</text>
    </svg>`
  );
export type ImageCdnProvider = 'auto' | 'generic' | 'oss' | 'qiniu' | 'cloudinary';
const IMAGE_CDN_PROVIDER = String(import.meta.env.VITE_IMAGE_CDN_PROVIDER || 'auto').toLowerCase() as ImageCdnProvider;

export function normalizeAssetUrl(url?: string | null) {
  if (!url) {
    return url ?? null;
  }
  const normalized = url.trim();
  if (!normalized) {
    return null;
  }
  if (normalized.startsWith('/uploads/')) {
    return normalized;
  }
  try {
    const origin = typeof window !== 'undefined' ? window.location.origin : 'http://localhost';
    const parsed = new URL(normalized, origin);
    if (parsed.pathname.startsWith('/uploads/')) {
      return `${parsed.pathname}${parsed.search}${parsed.hash}`;
    }
  } catch {
    return normalized;
  }
  return normalized;
}

type ImageUrlOptions = {
  width?: number;
  height?: number;
  quality?: number;
  mode?: 'cover' | 'contain';
  provider?: ImageCdnProvider;
};

function detectImageCdnProvider(normalizedUrl: string): Exclude<ImageCdnProvider, 'auto'> {
  // When production CDN domains are finalized, prefer tightening these host checks
  // to exact allowlists instead of relying on broad vendor URL characteristics.
  const lower = normalizedUrl.toLowerCase();
  if (lower.includes('res.cloudinary.com') || lower.includes('/image/upload/')) {
    return 'cloudinary';
  }
  if (lower.includes('clouddn.com') || lower.includes('qiniucdn.com') || lower.includes('imageview2')) {
    return 'qiniu';
  }
  if (lower.includes('aliyuncs.com') || lower.includes('x-oss-process') || lower.includes('oss-')) {
    return 'oss';
  }
  return 'generic';
}

function applyGenericImageParams(url: URL, options: ImageUrlOptions) {
  if (options.width) {
    url.searchParams.set('w', String(options.width));
  }
  if (options.height) {
    url.searchParams.set('h', String(options.height));
  }
  if (options.quality) {
    url.searchParams.set('q', String(options.quality));
  }
  if (options.mode) {
    url.searchParams.set('fit', options.mode);
  }
}

function applyOssImageParams(url: URL, options: ImageUrlOptions) {
  const segments = ['image/auto-orient,1'];
  const resizeParts: string[] = [];
  if (options.width) {
    resizeParts.push(`w_${options.width}`);
  }
  if (options.height) {
    resizeParts.push(`h_${options.height}`);
  }
  if (options.mode) {
    resizeParts.push(`m_${options.mode === 'contain' ? 'pad' : 'fill'}`);
  }
  if (resizeParts.length) {
    segments.push(`resize,${resizeParts.join(',')}`);
  }
  if (options.quality) {
    segments.push(`quality,q_${options.quality}`);
  }
  url.searchParams.set('x-oss-process', segments.join('/'));
}

function applyQiniuImageParams(url: URL, options: ImageUrlOptions) {
  const mode = options.mode === 'contain' ? 2 : 1;
  const segments = [`imageView2/${mode}`];
  if (options.width) {
    segments.push(`w/${options.width}`);
  }
  if (options.height) {
    segments.push(`h/${options.height}`);
  }
  if (options.quality) {
    segments.push(`q/${options.quality}`);
  }
  const joiner = url.search ? '|' : '?';
  url.search = `${url.search}${joiner}${segments.join('/')}`.replace(/^\?&?/, '?');
}

function applyCloudinaryImageParams(url: URL, options: ImageUrlOptions) {
  const parts = ['f_auto'];
  if (options.mode) {
    parts.push(`c_${options.mode === 'contain' ? 'fit' : 'fill'}`);
  }
  if (options.width) {
    parts.push(`w_${options.width}`);
  }
  if (options.height) {
    parts.push(`h_${options.height}`);
  }
  if (options.quality) {
    parts.push(`q_${options.quality}`);
  }
  url.pathname = url.pathname.replace('/image/upload/', `/image/upload/${parts.join(',')}/`);
}

export function buildImageUrl(url?: string | null, options: ImageUrlOptions = {}) {
  const normalized = normalizeAssetUrl(url);
  if (!normalized || normalized.startsWith('data:') || normalized.startsWith('blob:') || normalized.startsWith('/uploads/')) {
    return normalized;
  }
  const hasRemoteOrigin = /^https?:\/\//i.test(normalized) || normalized.startsWith('//');
  if (!hasRemoteOrigin) {
    return normalized;
  }
  try {
    const parsed = new URL(normalized, 'https://cdn.local');
    const provider = (options.provider && options.provider !== 'auto' ? options.provider : IMAGE_CDN_PROVIDER) === 'auto'
      ? detectImageCdnProvider(normalized)
      : ((options.provider && options.provider !== 'auto' ? options.provider : IMAGE_CDN_PROVIDER) as Exclude<ImageCdnProvider, 'auto'>);
    if (provider === 'oss') {
      applyOssImageParams(parsed, options);
    } else if (provider === 'qiniu') {
      applyQiniuImageParams(parsed, options);
    } else if (provider === 'cloudinary') {
      applyCloudinaryImageParams(parsed, options);
    } else {
      applyGenericImageParams(parsed, options);
    }
    if (normalized.startsWith('//')) {
      return parsed.toString().replace('https:', '');
    }
    return parsed.toString();
  } catch {
    return normalized;
  }
}

export function getAccessToken() {
  return uni.getStorageSync(ACCESS_TOKEN_KEY) as string;
}

export function getRefreshToken() {
  return uni.getStorageSync(REFRESH_TOKEN_KEY) as string;
}

export function setAuthTokens(accessToken: string, refreshToken: string) {
  uni.setStorageSync(ACCESS_TOKEN_KEY, accessToken);
  uni.setStorageSync(REFRESH_TOKEN_KEY, refreshToken);
}

export function clearAuthTokens() {
  uni.removeStorageSync(ACCESS_TOKEN_KEY);
  uni.removeStorageSync(REFRESH_TOKEN_KEY);
}

function redirectToLogin() {
  uni.showToast({ title: 'Please login again', icon: 'none' });
  setTimeout(() => {
    navigateToLogin();
  }, 120);
}

export function ensureAuthenticated() {
  if (getAccessToken()) {
    return true;
  }
  redirectToLogin();
  return false;
}

export function getVisitorId() {
  let visitorId = uni.getStorageSync(VISITOR_KEY) as string;
  if (!visitorId) {
    visitorId = `visitor_${Date.now()}`;
    uni.setStorageSync(VISITOR_KEY, visitorId);
  }
  return visitorId;
}

export function buildIdempotencyHeader(seed = 'req') {
  const suffix = Math.random().toString(36).slice(2, 10);
  return { 'X-Idempotency-Key': `${seed}-${Date.now()}-${suffix}` };
}

export async function request<T>(options: {
  url: string;
  method?: RequestMethod;
  data?: RequestPayload;
  auth?: boolean;
  header?: Record<string, string>;
  signal?: AbortSignal;
}): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const method = (options.method || 'GET') as UniApp.RequestOptions['method'];
    if (options.signal?.aborted) {
      reject(createAbortError());
      return;
    }
    let settled = false;
    const abortHandler = () => {
      if (settled) {
        return;
      }
      settled = true;
      cleanup();
      reject(createAbortError());
    };
    const cleanup = () => {
      options.signal?.removeEventListener('abort', abortHandler);
    };
    const requestTask = uni.request({
      url: `${API_BASE_URL}${options.url}`,
      method,
      data: options.data,
      header: {
        'Content-Type': 'application/json',
        ...(options.auth && getAccessToken() ? { Authorization: `Bearer ${getAccessToken()}` } : {}),
        ...(options.header || {}),
      },
      success: (response) => {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        if ((response.statusCode || 500) >= 200 && (response.statusCode || 500) < 300) {
          resolve(response.data as T);
          return;
        }
        if (response.statusCode === 401) {
          clearAuthTokens();
          redirectToLogin();
        }
        const detail = (response.data as { detail?: unknown } | undefined)?.detail;
        reject(new Error(typeof detail === 'string' ? detail : 'Request failed'));
      },
      fail: (error) => {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        if (isAbortedErrMsg(error.errMsg)) {
          reject(createAbortError());
          return;
        }
        reject(new Error(error.errMsg || 'Network error'));
      },
    });
    options.signal?.addEventListener('abort', abortHandler, { once: true });
  });
}

export async function uploadFile<T>(options: {
  url: string;
  filePath: string;
  name: string;
  auth?: boolean;
  formData?: Record<string, string>;
  signal?: AbortSignal;
}): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    if (options.signal?.aborted) {
      reject(createAbortError());
      return;
    }
    let settled = false;
    const abortHandler = () => {
      if (settled) {
        return;
      }
      settled = true;
      cleanup();
      uploadTask.abort();
      reject(createAbortError());
    };
    const cleanup = () => {
      options.signal?.removeEventListener('abort', abortHandler);
    };
    const uploadTask = uni.uploadFile({
      url: `${API_BASE_URL}${options.url}`,
      filePath: options.filePath,
      name: options.name,
      formData: options.formData,
      header: {
        ...(options.auth && getAccessToken() ? { Authorization: `Bearer ${getAccessToken()}` } : {}),
      },
      success: (response) => {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        if (response.statusCode >= 200 && response.statusCode < 300) {
          try {
            resolve(JSON.parse(response.data) as T);
          } catch {
            reject(new Error('Invalid upload response'));
          }
          return;
        }
        if (response.statusCode === 401) {
          clearAuthTokens();
          redirectToLogin();
        }
        try {
          const parsed = JSON.parse(response.data) as { detail?: string };
          reject(new Error(parsed.detail || 'Upload failed'));
        } catch {
          reject(new Error('Upload failed'));
        }
      },
      fail: (error) => {
        if (settled) {
          return;
        }
        settled = true;
        cleanup();
        if (isAbortedErrMsg(error.errMsg)) {
          reject(createAbortError());
          return;
        }
        reject(new Error(error.errMsg || 'Upload failed'));
      },
    });
    options.signal?.addEventListener('abort', abortHandler, { once: true });
  });
}

export function buildCustomerServiceWsUrl(conversationId: number, visitor: string) {
  const origin = getApiOrigin();
  const wsOrigin = origin.replace(/^http/, 'ws');
  return `${wsOrigin}/ws/cs/${conversationId}?visitor=${encodeURIComponent(visitor)}`;
}

export function buildOrderRealtimeWsUrl(token: string) {
  const origin = getApiOrigin();
  const wsOrigin = origin.replace(/^http/, 'ws');
  return `${wsOrigin}/api/ws/store/orders?token=${encodeURIComponent(token)}`;
}

function getApiOrigin() {
  if (/^https?:\/\//i.test(API_BASE_URL)) {
    return API_BASE_URL.replace(/\/api$/, '');
  }
  if (typeof window !== 'undefined') {
    return window.location.origin;
  }
  return 'http://localhost:8000';
}

export function formatCurrency(value?: string | number | null) {
  const numericValue = Number(value || 0);
  return `￥${numericValue.toFixed(2)}`;
}
