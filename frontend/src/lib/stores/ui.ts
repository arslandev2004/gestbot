import { createStore } from "./createStore";

export type Theme = "system" | "light" | "dark";
export type Accent = "blue" | "violet" | "emerald" | "cyan" | "orange" | "rose";
export type SidebarMode = "auto" | "expanded" | "compact";
export const ACCENTS: readonly Accent[] = ["blue", "violet", "emerald", "cyan", "orange", "rose"];
export const SIDEBAR_MODES: readonly SidebarMode[] = ["auto", "expanded", "compact"];

export interface Preferences {
  theme: Theme;
  accent: Accent;
  sidebar: SidebarMode;
  reducedMotion: boolean;
  announcements: boolean;
  skeleton: boolean;
}

const KEY = "gestro.preferences";
const DEFAULTS: Preferences = { theme: "dark", accent: "blue", sidebar: "auto", reducedMotion: false, announcements: true, skeleton: true };

function load(): Preferences {
  try {
    const stored: unknown = JSON.parse(localStorage.getItem(KEY) ?? "null");
    if (!stored || typeof stored !== "object") return DEFAULTS;
    const value = stored as Partial<Record<keyof Preferences, unknown>>;
    return {
      theme: value.theme === "light" || value.theme === "dark" || value.theme === "system" ? value.theme : DEFAULTS.theme,
      accent: ACCENTS.find((a) => a === value.accent) ?? DEFAULTS.accent,
      sidebar: SIDEBAR_MODES.find((m) => m === value.sidebar) ?? DEFAULTS.sidebar,
      reducedMotion: value.reducedMotion === true,
      announcements: value.announcements !== false,
      skeleton: value.skeleton !== false,
    };
  } catch {
    return DEFAULTS;
  }
}

/* Only look-and-feel choices are saved. No predictions, history or tokens. */
export const preferenceStore = createStore<Preferences>(load());
preferenceStore.subscribe(() => {
  try {
    localStorage.setItem(KEY, JSON.stringify(preferenceStore.get()));
  } catch {
    /* storage can be blocked; the choice then lasts until reload */
  }
});

/* The saved theme and accent go onto <html> as soon as this module loads, before React draws anything. */
export const prefersDark = (theme: Theme): boolean =>
  theme === "dark" || (theme === "system" && (window.matchMedia?.("(prefers-color-scheme: dark)").matches ?? false));
if (typeof document !== "undefined") {
  const { theme, accent } = preferenceStore.get();
  document.documentElement.dataset.theme = prefersDark(theme) ? "dark" : "light";
  document.documentElement.dataset.accent = accent;
}

export const setPreference = <Key extends keyof Preferences>(key: Key, value: Preferences[Key]) =>
  preferenceStore.set((p) => ({ ...p, [key]: value }));

export interface Toast {
  id: number;
  kind: "success" | "error";
  message: string;
}

export const toastStore = createStore<Toast[]>([]);
let toastId = 0;

export function dismissToast(id: number): void {
  toastStore.set((list) => list.filter((toast) => toast.id !== id));
}

export function notify(message: string, kind: Toast["kind"] = "success"): void {
  const id = ++toastId;
  toastStore.set((list) => [...list.slice(-2), { id, kind, message }]);
  if (kind !== "error") setTimeout(() => dismissToast(id), 5000);
}

export const announcementStore = createStore({ polite: "", urgent: "" });

export function announce(message: string, urgent = false): void {
  announcementStore.set(urgent ? { polite: "", urgent: message } : { polite: message, urgent: "" });
}
