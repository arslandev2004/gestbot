import { beforeEach, describe, expect, it } from "vitest";
import { LiveImitation } from "../src/features/imitation/live";
import { GAP_CAP_MS, listSaved, parse, plan, Recorder, remove, save, type Recording } from "../src/features/imitation/sequence";
import type { Prediction } from "../src/types/api";

const shown = (id: string, source: "static" | "dynamic" = "static") => ({ id, source, confidence: 0.9 });
beforeEach(() => localStorage.clear());

describe("recorder", () => {
  it("stores order, start and duration, and nothing else", () => {
    const r = new Recorder();
    r.start(1000);
    r.change(shown("fist"), 1500);
    r.change(null, 2500);
    r.change(shown("class_03", "dynamic"), 4000);
    const recording = r.stop(6000, "demo");
    expect(recording.steps.map((s) => [s.id, s.at_ms, s.duration_ms])).toEqual([["fist", 500, 1000], ["class_03", 3000, 2000]]);
    expect(JSON.stringify(recording)).not.toMatch(/landmark|frame|image/i);
    expect(r.recording).toBe(false);
  });

  it("ignores changes when not recording and drops flickers", () => {
    const r = new Recorder();
    r.change(shown("fist"), 100);
    r.start(0);
    r.change(shown("one"), 100);
    r.change(shown("two_up"), 180); // `one` lasted 80 ms
    expect(r.stop(1000).steps.map((s) => s.id)).toEqual(["two_up"]);
  });

  it("records what the live controller accepted, end to end", () => {
    const live = new LiveImitation(), r = new Recorder();
    r.start(0);
    live.subscribe((s, now) => r.change(s, now));
    const hand = [{ status: "recognized", label: "like", score: 0.95 } as Prediction];
    for (let t = 0; t <= 2000; t += 100) { live.onPredictions(hand, t); live.tick(t); }
    for (let t = 2100; t <= 3500; t += 100) { live.onPredictions([], t); live.tick(t); }
    const steps = r.stop(3500).steps;
    expect(steps).toHaveLength(1);
    expect(steps[0]).toMatchObject({ id: "like", category: "static" });
    expect(steps[0]?.duration_ms).toBeGreaterThan(1000);
  });
});

describe("replay plan", () => {
  const rec = (steps: Recording["steps"]): Recording => ({ version: 1, name: "x", created: "c", steps });
  const step = (id: string, at_ms: number, duration_ms: number) => ({ id, name: id, category: "static" as const, source: "x", at_ms, duration_ms, confidence: 1 });

  it("keeps order, caps long pauses and skips what cannot be animated", () => {
    const { cues, skipped, total } = plan(rec([step("fist", 0, 1000), step("class_20", 1500, 800), step("like", 9000, 1000)]));
    expect(cues.map((c) => c.id)).toEqual(["fist", null, "like"]);
    expect(cues[1]?.hold).toBe(GAP_CAP_MS);
    expect(skipped.map((s) => s.id)).toEqual(["class_20"]);
    expect(total).toBe(1000 + GAP_CAP_MS + 1000);
  });

  it("plays short gestures for a readable minimum", () => {
    expect(plan(rec([step("fist", 0, 150)])).cues[0]?.hold).toBe(400);
  });
});

describe("saving", () => {
  it("saves, lists, removes and validates imports", () => {
    const r: Recording = { version: 1, name: "a", created: "2026-01-01", steps: [] };
    save(r);
    expect(listSaved()).toHaveLength(1);
    expect(remove("2026-01-01")).toHaveLength(0);
    expect(parse(JSON.stringify(r))).toEqual(r);
    expect(parse("{not json")).toBeNull();
    expect(parse(JSON.stringify({ version: 1, steps: [{ id: 3 }] }))).toBeNull();
  });
});
