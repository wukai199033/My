const responseCache = new Map<string, unknown>();

export function isAbortError(error: unknown) {
  return error instanceof Error && error.message === 'Request aborted';
}

export async function resolveCached<T>(key: string, loader: () => Promise<T>, options?: { force?: boolean }) {
  if (!options?.force && responseCache.has(key)) {
    return responseCache.get(key) as T;
  }
  const data = await loader();
  responseCache.set(key, data);
  return data;
}

export function clearDynamicCache(prefix?: string) {
  if (!prefix) {
    responseCache.clear();
    return;
  }
  Array.from(responseCache.keys()).forEach((key) => {
    if (key.startsWith(prefix)) {
      responseCache.delete(key);
    }
  });
}
