/* Which recognition panels the Live Studio shows. Display only: both recognisers keep running and Stop always works. */
import { createStore } from "./stores/createStore";

export type LiveView = "both" | "static" | "dynamic";
export const liveViewStore = createStore<LiveView>("both");

/* The "Precise test" button's own countdown, so the camera overlay can show it. */
export const recordUiStore = createStore<{ count: number | null }>({ count: null });
