const PREFIX = 'storefront-after-sale-return-address';

function buildKey(afterSaleId: number) {
  return `${PREFIX}:${afterSaleId}`;
}

function xorTransform(input: string, salt: string) {
  return input
    .split('')
    .map((char, index) => String.fromCharCode(char.charCodeAt(0) ^ salt.charCodeAt(index % salt.length)))
    .join('');
}

function encodePayload(payload: Record<string, unknown>, salt: string) {
  const raw = JSON.stringify(payload);
  const transformed = xorTransform(raw, salt);
  return btoa(unescape(encodeURIComponent(transformed)));
}

function decodePayload<T>(value: string, salt: string): T | null {
  try {
    const transformed = decodeURIComponent(escape(atob(value)));
    const raw = xorTransform(transformed, salt);
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function storeEncryptedReturnAddress(afterSaleId: number, payload: { token: string; snapshot?: Record<string, unknown> | null }) {
  const salt = buildKey(afterSaleId);
  uni.setStorageSync(buildKey(afterSaleId), encodePayload(payload, salt));
}

export function readEncryptedReturnAddress(afterSaleId: number): { token: string; snapshot?: Record<string, unknown> | null } | null {
  const raw = uni.getStorageSync(buildKey(afterSaleId));
  if (!raw) {
    return null;
  }
  return decodePayload<{ token: string; snapshot?: Record<string, unknown> | null }>(String(raw), buildKey(afterSaleId));
}

export function clearEncryptedReturnAddress(afterSaleId: number) {
  uni.removeStorageSync(buildKey(afterSaleId));
}
