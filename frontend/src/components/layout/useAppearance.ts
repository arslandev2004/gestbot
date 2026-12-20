import { useEffect } from "react";
import { useStore } from "../../lib/stores/createStore";
import { preferenceStore, setPreference } from "../../lib/stores/ui";
import { useMediaQuery } from "./useMediaQuery";

/* Applies the theme and motion choices to <html>, where the tokens read them. */
export function useAppearance() {
  const theme = useStore(preferenceStore, (p) => p.theme);
  const accent = useStore(preferenceStore, (p) => p.accent);
  const reducedMotion = useStore(preferenceStore, (p) => p.reducedMotion);
  const systemDark = useMediaQuery("(prefers-color-scheme: dark)");
  const dark = theme === "dark" || (theme === "system" && systemDark);
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    document.documentElement.dataset.accent = accent;
    document.documentElement.dataset.motion = reducedMotion ? "reduce" : "full";
  }, [dark, accent, reducedMotion]);
  return { dark, toggle: () => setPreference("theme", dark ? "light" : "dark") };
}
