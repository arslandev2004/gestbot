import { cleanup, configure } from "@testing-library/react";
import { afterEach, vi } from "vitest";

configure({ asyncUtilTimeout: 5000 });

/* Browser features jsdom does not have. */
const browser = typeof window !== "undefined";
if (browser) {
window.matchMedia ??= (query: string) => ({
  matches: false, media: query, onchange: null, addEventListener() {}, removeEventListener() {},
  addListener() {}, removeListener() {}, dispatchEvent: () => false,
});
window.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
window.scrollTo = () => {};
}

afterEach(async () => {
  if (!browser) return;
  cleanup();
  const { resetStores } = await import("../src/lib/stores/stores");
  const { trialStore } = await import("../src/features/lab/trials");
  resetStores();
  trialStore.reset();
  localStorage.clear();
  vi.useRealTimers();
});
