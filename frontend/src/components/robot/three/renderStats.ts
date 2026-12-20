import { createStore } from "../../../lib/stores/createStore";

export interface RenderStats { fps: number; renderMs: number; calls: number }
export const renderStats = createStore<RenderStats | null>(null);
