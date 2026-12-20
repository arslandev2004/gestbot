/* The dynamic gesture catalogue. It is read from the backend (configs/dynamic_gesture_catalogue.json is the one
   source of truth) and never defined here. Names are provisional project labels, not official dataset names.
   Nothing in this module can move the robot. */
import { useEffect } from "react";
import { backend } from "./backend/client";
import { createStore, useStore } from "./stores/createStore";

export type Category = "navigation" | "robot_movement" | "social" | "system" | "experimental";
export type MappingState = "proposed" | "approved" | "disabled";
export type Verification = "verified" | "provisional" | "needs_review";
export type ReliabilityLevel = "good" | "moderate" | "low" | "experimental";

export interface CatalogueGesture {
  class_id: number;
  label: string;
  name: string; // the PHYSICAL gesture name (project-defined, provisional)
  functional_name: string; // what the user wants the robot to do
  functional_intent: string | null;
  model: "dynamic_svm";
  min_confidence: number;
  demonstration_asset: string;
  action_name?: string | null;
  robot_response?: string | null;
  robot_supports_intent?: boolean;
  name_status: "provisional" | "verified";
  category: Category;
  motion: string;
  summary: string;
  instructions: string[];
  starting_position: string;
  movement: string;
  orientation: string;
  robot_meaning: string;
  robot: { state: MappingState; action: string | null; candidate_action?: string | null; note: string };
  verification: Verification;
  reliability: { level: ReliabilityLevel; cv_recall: number; cv_accepted_share: number; accepted_wrong: number };
  limitations: string[];
  evidence: string;
}
export interface GestureCatalogue { version: number; source: string; threshold: number; gestures: CatalogueGesture[] }

export const CATEGORY_NAMES: Record<Category, string> = {
  navigation: "Navigation", robot_movement: "Robot movement", social: "Social interaction",
  system: "System control", experimental: "Experimental",
};
export interface RobotActionInfo { name: string; category: Category; response: string }
export interface StaticEntry { label: string; model: "static_e8"; action: string; functional_name: string; category: Category; mapping_state: "enabled"; instant_stop: boolean }
export interface GestureRegistry {
  actions: Record<string, RobotActionInfo>;
  command_sources: string[];
  implemented_sources: string[];
  threshold_dynamic: number;
  static: StaticEntry[];
  dynamic: CatalogueGesture[];
}
export const VERIFICATION_NAMES: Record<Verification, string> = {
  verified: "Verified", provisional: "Provisional name", needs_review: "Needs review",
};
export const RELIABILITY_NAMES: Record<ReliabilityLevel, string> = {
  good: "Recognised well", moderate: "Sometimes rejected", low: "Often rejected", experimental: "Experimental",
};
export const MAPPING_NAMES: Record<MappingState, string> = {
  proposed: "Proposed (not enabled)", approved: "Approved", disabled: "No robot action",
};

export type CatalogueState = { status: "idle" | "loading" | "ready" | "error"; catalogue: GestureCatalogue | null };
export const catalogueStore = createStore<CatalogueState>({ status: "idle", catalogue: null });

export function loadCatalogue(force = false): void {
  const { status } = catalogueStore.get();
  if (!force && (status === "loading" || status === "ready")) return;
  catalogueStore.set({ status: "loading", catalogue: null });
  backend.dynamicCatalogue().then(
    (catalogue) => catalogueStore.set(Array.isArray(catalogue?.gestures) ? { status: "ready", catalogue } : { status: "error", catalogue: null }),
    () => catalogueStore.set({ status: "error", catalogue: null }),
  );
}

export const registryStore = createStore<{ status: CatalogueState["status"]; registry: GestureRegistry | null }>({ status: "idle", registry: null });

export function loadRegistry(force = false): void {
  const { status } = registryStore.get();
  if (!force && (status === "loading" || status === "ready")) return;
  registryStore.set({ status: "loading", registry: null });
  backend.gestureRegistry().then(
    (registry) => registryStore.set(Array.isArray(registry?.dynamic) && registry.actions ? { status: "ready", registry } : { status: "error", registry: null }),
    () => registryStore.set({ status: "error", registry: null }),
  );
}

export function useRegistry(enabled = true) {
  const state = useStore(registryStore);
  useEffect(() => { if (enabled) loadRegistry(); }, [enabled]);
  return state;
}

export function useCatalogue(enabled = true): CatalogueState {
  const state = useStore(catalogueStore);
  useEffect(() => { if (enabled) loadCatalogue(); }, [enabled]);
  return state;
}

/* "class_09" -> "Class 09" when nothing better is known. */
export const fallbackTitle = (label: string) => label.replace("class_", "Class ");

export function findGestureByLabel(catalogue: GestureCatalogue | null, label: string | null | undefined): CatalogueGesture | undefined {
  return label ? catalogue?.gestures.find((g) => g.label === label) : undefined;
}

/* The display name of a class; an unknown class gets a safe generic name. */
export function gestureName(catalogue: GestureCatalogue | null, label: string | null | undefined): string {
  if (!label) return "—";
  return findGestureByLabel(catalogue, label)?.functional_name ?? fallbackTitle(label);
}

export function filterGestures(gestures: readonly CatalogueGesture[], query: string, category: Category | "all",
  reliability: ReliabilityLevel | "all"): CatalogueGesture[] {
  const q = query.trim().toLowerCase();
  return gestures.filter((g) =>
    (category === "all" || g.category === category)
    && (reliability === "all" || g.reliability.level === reliability)
    && (!q || g.name.toLowerCase().includes(q) || g.functional_name.toLowerCase().includes(q) || g.label.includes(q) || String(g.class_id) === q.replace(/^class[_ ]?0*/, "") || g.summary.toLowerCase().includes(q)));
}
