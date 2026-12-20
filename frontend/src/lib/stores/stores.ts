import type { AslRuntime, Decision, DynamicRecognition, Metrics, ModelInfo, Prediction, RobotStatus, SystemStatus } from "../../types/api";
import { createStore } from "./createStore";

export const HISTORY_LIMIT = 50;

export type SessionState = "off" | "running" | "paused";

export interface LogEntry {
  id: string;
  time: string;
  title: string;
  detail: string;
}

export const initialRobot: RobotStatus = {
  state: "idle", latched: false, reason: "startup", revision: 0, updated_at: new Date().toISOString(),
  action: null, speed: 2, muted: false, position: { x: 0, y: 0 }, heading: "right", last_action: null,
};

export const robotStore = createStore<RobotStatus>(initialRobot);
export const decisionStore = createStore<Decision | null>(null);
export const predictionStore = createStore<Prediction[]>([]);
export const predictionHistoryStore = createStore<Prediction[]>([]);
export const commandStore = createStore<LogEntry[]>([]);
export const sessionStore = createStore<SessionState>("off");
export const interpretationStore = createStore<string>("");
export const systemStore = createStore<SystemStatus | null>(null);
export const modelStore = createStore<ModelInfo | null>(null);

/* The connection to the backend. "off" means simulation mode. */
export interface Link {
  state: "off" | "connecting" | "connected" | "reconnecting";
  error: string | null;
}
export const linkStore = createStore<Link>({ state: "off", error: null });
export const metricsStore = createStore<Metrics | null>(null);
export const aslStore = createStore<AslRuntime | null>(null);
export const dynamicStore = createStore<DynamicRecognition | null>(null);

export const isLive = (link: Link) => link.state === "connected" || link.state === "reconnecting";

export function resetStores(): void {
  [robotStore, decisionStore, predictionStore, predictionHistoryStore, commandStore,
    sessionStore, interpretationStore, systemStore, modelStore, manualOverrideStore, linkStore, metricsStore, dynamicStore, aslStore].forEach((store) => store.reset());
}

export function addCapped<Item>(list: Item[], ...items: Item[]): Item[] {
  return [...items, ...list].slice(0, HISTORY_LIMIT);
}

/* While on, gestures are ignored except the safety stop. */
export const manualOverrideStore = createStore(false);
