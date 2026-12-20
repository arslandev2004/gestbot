/* ASL results driving the humanoid: made-up results, no camera, no model. */
import { describe, expect, it } from "vitest";
import { ASL_ENTRIES, ASL_UNANIMATED } from "../src/features/imitation/aslAnimations";
import { LiveImitation } from "../src/features/imitation/live";
import { findAsl, findEntry } from "../src/features/imitation/registry";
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
  it("leave out signs with no usable written reference", () => {
    expect(findAsl("no")).toBeUndefined();
    expect(findAsl("food")).toBeUndefined();
    expect(Object.keys(ASL_UNANIMATED)).toEqual(expect.arrayContaining(["no", "food"]));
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
    c.onAsl(result("food"), 1, 1000);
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
    expect(deriveAslOverlay(runtime({ state: "starting" }), 0, 0)?.detail).toMatch(/Starting/);
    expect(deriveAslOverlay(runtime({}), 0, 0)).toMatchObject({ title: "ASL ready", detail: "Raise your hand and sign" });
    expect(deriveAslOverlay(runtime({ phase: "signing" }), 0, 0)?.detail).toMatch(/Lower your hands/);
    expect(deriveAslOverlay(runtime({ phase: "deciding" }), 0, 0)?.title).toMatch(/Working out/);
  });
  it("shows the word, or why it was not accepted, for a few seconds", () => {
    const last = { status: "accepted", id: "water", confidence: 0.82 } as never;
    expect(deriveAslOverlay(runtime({ last }), 1000, 2000)).toMatchObject({ tone: "ok", detail: "water · 82%" });
    expect(deriveAslOverlay(runtime({ last }), 1000, 9000)?.title).toBe("ASL ready");
    const short = { status: "rejected", reason: "too_short" } as never;
    expect(deriveAslOverlay(runtime({ last: short }), 1000, 2000)?.detail).toMatch(/longer/);
  });
});
