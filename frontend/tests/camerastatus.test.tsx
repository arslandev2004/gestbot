import { act } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { COOLDOWN_MS, RESULT_SHOW_MS, deriveOverlay, reportedStore, watchResults, type Reported } from "../src/features/studio/CameraStatus";
import type { GestureCatalogue } from "../src/lib/catalogue";
import { dynamicStore } from "../src/lib/stores/stores";
import type { DynamicRecognition } from "../src/types/api";
import fixture from "./fixtures_catalogue.json";

const CAT = fixture as unknown as GestureCatalogue;
const base: DynamicRecognition = {
  shadow: true, command_enabled: false, model: "loaded", route: "none", route_reason: null, movement: "stationary", state: "idle", class_id: null,
  label: null, confidence: null, threshold: 0.647685, age_s: null, would_mask_static: false, segments: 0, accepted: 0, live_listening: true, result_seq: 0,
};
const got = (at: number, more: Partial<Reported> = {}): Reported => ({ key: "k", kind: "live", at, label: "class_12", confidence: 0.87, text: "Greet (wave)", accepted: true, ...more });
afterEach(() => { dynamicStore.reset(); reportedStore.set(null); });

describe("camera status overlay", () => {
  it("says nothing without a loaded model, and Listening when idle", () => {
    expect(deriveOverlay(null, null, null, 0)).toBeNull();
    expect(deriveOverlay({ ...base, model: "loading" }, null, null, 0)).toBeNull();
    expect(deriveOverlay(base, null, null, 0)).toMatchObject({ title: "Listening", tone: "info" });
    expect(deriveOverlay({ ...base, live_listening: false }, null, null, 0)).toBeNull();
  });

  it("follows a recording: get ready, perform now, working out", () => {
    expect(deriveOverlay(base, 3, null, 0)).toMatchObject({ title: "Get ready", detail: "3" });
    expect(deriveOverlay({ ...base, capture: { id: 1, phase: "recording", seconds: 2.5 } }, null, null, 0)).toMatchObject({ title: "Perform the gesture now", tone: "warning" });
    expect(deriveOverlay({ ...base, capture: { id: 1, phase: "classifying", seconds: 2.5 } }, null, null, 0)).toMatchObject({ title: "Working out the result…" });
  });

  it("tells you what you performed, with a cooldown first, then listens again", () => {
    const r = got(1000);
    const early = deriveOverlay(base, null, r, 1000 + 500);
    expect(early).toMatchObject({ title: "You performed", tone: "ok", chip: "Cooldown" });
    expect(early?.detail).toBe("Greet (wave) · 87%");
    expect(deriveOverlay(base, null, r, 1000 + COOLDOWN_MS + 10)?.chip).toBeUndefined();
    expect(deriveOverlay(base, null, r, 1000 + RESULT_SHOW_MS + 10)).toMatchObject({ title: "Listening" });
  });

  it("a recording that was not recognised says why instead of naming a gesture", () => {
    expect(deriveOverlay(base, null, got(0, { accepted: false, label: null, confidence: null, text: "Confidence too low" }), 100))
      .toMatchObject({ title: "Not recognised", tone: "warning", detail: "Confidence too low" });
  });

  it("remembers each new live result and each finished recording once, with the provisional name", () => {
    const stop = watchResults(CAT);
    act(() => dynamicStore.set({ ...base, state: "accepted", label: "class_12", class_id: 12, confidence: 0.9, result_seq: 1 }));
    expect(reportedStore.get()).toMatchObject({ kind: "live", text: "Greet (wave)", accepted: true });
    const first = reportedStore.get();
    act(() => dynamicStore.set({ ...base, state: "accepted", label: "class_12", class_id: 12, confidence: 0.9, result_seq: 1 }));
    expect(reportedStore.get()).toBe(first); // the same result is not announced twice
    act(() => dynamicStore.set({ ...base, capture: { id: 3, phase: "done", seconds: 2.5, state: "low_confidence", confidence: 0.4 } }));
    expect(reportedStore.get()).toMatchObject({ kind: "capture", accepted: false });
    expect(reportedStore.get()?.text).toContain("Confidence too low");
    act(() => dynamicStore.set({ ...base, capture: { id: 4, phase: "done", seconds: 2.5, state: "accepted", label: "class_23", confidence: 0.8 } }));
    expect(reportedStore.get()).toMatchObject({ kind: "capture", text: "Celebrate (pulse)", accepted: true });
    stop();
  });
});
