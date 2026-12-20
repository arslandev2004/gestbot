/* ASL results driving the humanoid: made-up results, no camera, no model. */
import { describe, expect, it } from "vitest";
import { ASL_ENTRIES, ASL_UNANIMATED } from "../src/features/imitation/aslAnimations";
import { LiveImitation } from "../src/features/imitation/live";
import { findAsl, findEntry } from "../src/features/imitation/registry";
import { ASL_CANDIDATES } from "../src/features/academy/aslVocabulary";
import { fromAsl } from "../src/lib/recognition/unified";
import type { AslResult } from "../src/types/api";

const result = (id: string | null, o: Partial<AslResult> = {}): AslResult => ({
  status: "accepted", reason: null, id, confidence: 0.9, top: [], duration_ms: 1200, frames: 30, inference_ms: 60,
  latency_ms: 70, threshold: 0.5, ...o });

describe("ASL animations", () => {
  it("never reuse a static or dynamic id and are all labelled approximate", () => {
    for (const e of ASL_ENTRIES) {
      expect(findEntry(e.id)).toBeUndefined();
      expect(e.fidelity).toBe("approximate");
      expect(e.note).toBeTruthy();
      expect(e.animation?.keys.length).toBeGreaterThan(1);
    }
  });
  it("cover every one of the 15 test words, so the humanoid can perform whatever is recognised", () => {
    for (const id of Object.keys(ASL_CANDIDATES)) {
      const entry = findAsl(id);
      expect(entry?.animation?.keys.length, id).toBeGreaterThan(1);
      expect(entry?.animation?.ms, id).toBeGreaterThan(0);
    }
    expect(Object.keys(ASL_UNANIMATED)).toEqual([]);
  });
});

describe("live controller with ASL", () => {
  it("plays an accepted word with an animation once", () => {
    const c = new LiveImitation();
    c.onAsl(result("thankyou"), 1, 1000);
    expect(c.tick(1100).shown).toMatchObject({ id: "thankyou", source: "asl" });
    expect(c.tick(1100).status).toBe("playing");
  });
  it("says so for a recognised word without an animation, and shows nothing", () => {
    const c = new LiveImitation();
    c.onAsl(result("zebra"), 1, 1000);
    const view = c.tick(1100);
    expect(view.shown).toBeNull();
    expect(view.detail).toMatch(/no animation/i);
  });
  it("ignores rejected attempts and the same result seen twice", () => {
    const c = new LiveImitation();
    c.onAsl(result("water", { status: "rejected", reason: "low_confidence" }), 1, 1000);
    expect(c.tick(1100).shown).toBeNull();
    c.onAsl(result("water"), 2, 1200);
    c.reset();
    c.onAsl(result("water"), 2, 1300);
    expect(c.tick(1400).shown).toBeNull();
  });
  it("STOP (reset) ends an ASL animation", () => {
    const c = new LiveImitation();
    c.onAsl(result("happy"), 1, 1000);
    c.reset();
    expect(c.tick(1100).shown).toBeNull();
  });
});

describe("unified events", () => {
  it("only accepted words become recognition events", () => {
    expect(fromAsl(result("yes"), "Yes", 5)).toMatchObject({ category: "asl", id: "yes", latency_ms: 70 });
    expect(fromAsl(result("yes", { status: "rejected", reason: "low_confidence" }), "Yes", 5)).toBeNull();
  });
});

import { deriveAslOverlay } from "../src/features/studio/CameraStatus";
import type { AslRuntime } from "../src/types/api";

describe("camera guidance in the ASL context", () => {
  const runtime = (o: Partial<AslRuntime>) => ({ active: true, state: "ready", phase: "waiting", last: null, segments: 0, ...o }) as AslRuntime;
  it("tells the person what to do at each phase", () => {
    expect(deriveAslOverlay(null, 0, 0)).toBeNull();
    expect(deriveAslOverlay(runtime({ state: "starting" }), 0, 0)?.detail).toMatch(/Loading/);
    expect(deriveAslOverlay(runtime({}), 0, 0)).toMatchObject({ title: "", detail: "Raise your hand and sign one word" });
    expect(deriveAslOverlay(runtime({ phase: "signing" }), 0, 0)?.detail).toMatch(/lower your hands/i);
    expect(deriveAslOverlay(runtime({ phase: "deciding" }), 0, 0)?.detail).toMatch(/Working out/);
  });
  it("shows the word, or why it was not accepted, for a few seconds", () => {
    const last = { status: "accepted", id: "water", confidence: 0.82 } as never;
    expect(deriveAslOverlay(runtime({ last }), 1000, 2000)).toMatchObject({ tone: "ok", detail: "Heard: Water · 82%" });
    expect(deriveAslOverlay(runtime({ last }), 1000, 9000)?.detail).toBe("Raise your hand and sign one word");
    const short = { status: "rejected", reason: "too_short" } as never;
    expect(deriveAslOverlay(runtime({ last: short }), 1000, 2000)?.detail).toMatch(/Too short/);
  });
});

describe("ASL-only mode", () => {
  const pose = (label: string) => [{ prediction_id: "x", timestamp: "", status: "recognized", label, score: 0.95, handedness: null,
    hand_id: 0, accepted: true, rejection_reason: null }] as import("../src/types/api").Prediction[];

  it("never copies a static pose", () => {
    const c = new LiveImitation();
    c.setMode("asl");
    for (let t = 1000; t <= 3000; t += 100) { c.onPredictions(pose("fist"), t); expect(c.tick(t).shown).toBeNull(); }
    expect(c.tick(3000).detail).toMatch(/ASL/);
  });
  it("never plays a movement", () => {
    const c = new LiveImitation();
    c.setMode("asl");
    c.onDynamic({ state: "accepted", label: "class_13", confidence: 0.9, result_seq: 1, age_s: 0 } as never, 1000);
    c.onDynamic({ state: "accepted", label: "class_13", confidence: 0.9, result_seq: 2, age_s: 0 } as never, 1100);
    expect(c.tick(1200).shown).toBeNull();
  });
  it("still plays an accepted ASL word, and a pose cannot cut it short", () => {
    const c = new LiveImitation();
    c.setMode("asl");
    c.onAsl(result("thankyou"), 1, 1000);
    expect(c.tick(1100).shown).toMatchObject({ id: "thankyou", source: "asl" });
    for (let t = 1100; t < 1900; t += 100) { c.onPredictions(pose("stop"), t); expect(c.tick(t).shown?.source).toBe("asl"); }
  });
});
