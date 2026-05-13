import { createSSRApp } from "vue";
import { createPinia } from "pinia";
import App from "./App.vue";
import StorefrontPageShell from "./components/StorefrontPageShell.vue";
import "./styles/theme.scss";
import { logError } from "./utils/logger";

const DYNAMIC_IMPORT_ERROR_PATTERN = /Failed to fetch dynamically imported module|Importing a module script failed|Loading CSS chunk/i;
const DYNAMIC_IMPORT_RELOAD_KEY = "__storefront_dynamic_import_reloaded__";

function shouldReloadForDynamicImportError(error: unknown) {
  if (typeof window === "undefined") {
    return false;
  }
  const message = error instanceof Error ? error.message : String(error ?? "");
  if (!DYNAMIC_IMPORT_ERROR_PATTERN.test(message)) {
    return false;
  }
  if (window.sessionStorage.getItem(DYNAMIC_IMPORT_RELOAD_KEY) === "1") {
    return false;
  }
  window.sessionStorage.setItem(DYNAMIC_IMPORT_RELOAD_KEY, "1");
  window.setTimeout(() => {
    window.location.reload();
  }, 60);
  return true;
}

export function createApp() {
  const app = createSSRApp(App);
  app.use(createPinia());
  app.component("StorefrontPageShell", StorefrontPageShell);
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(DYNAMIC_IMPORT_RELOAD_KEY);
    app.config.errorHandler = (error, instance, info) => {
      if (shouldReloadForDynamicImportError(error)) {
        return;
      }
      logError(`Unhandled app error: ${info}`, { error, instance });
    };
    window.addEventListener("unhandledrejection", (event) => {
      if (shouldReloadForDynamicImportError(event.reason)) {
        event.preventDefault();
      }
    });
  }
  return {
    app,
  };
}
