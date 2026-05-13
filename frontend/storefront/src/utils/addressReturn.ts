export const ADDRESS_RETURN_PATH_STORAGE_KEY = 'storefront-address-return-path';

export function setAddressReturnPath(path: string) {
  if (!path) {
    return;
  }
  uni.setStorageSync(ADDRESS_RETURN_PATH_STORAGE_KEY, path);
}

export function consumeAddressReturnPath() {
  const rawValue = uni.getStorageSync(ADDRESS_RETURN_PATH_STORAGE_KEY);
  if (!rawValue) {
    return null;
  }
  uni.removeStorageSync(ADDRESS_RETURN_PATH_STORAGE_KEY);
  return String(rawValue);
}

