const LOG_PREFIX = "[storefront]";

function isDevEnvironment() {
  return import.meta.env.DEV;
}

export function logWarn(message: string, context?: unknown) {
  if (!isDevEnvironment()) {
    return;
  }
  console.warn(`${LOG_PREFIX} ${message}`, context);
}

export function logError(message: string, context?: unknown) {
  if (!isDevEnvironment()) {
    return;
  }
  console.error(`${LOG_PREFIX} ${message}`, context);
}
