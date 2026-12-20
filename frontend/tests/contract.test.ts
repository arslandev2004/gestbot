// @vitest-environment node
/* The frontend must agree with the Python side and the approved design. */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { SHAPES, handPoints } from "../src/components/hand/handShape";
import { ALL_GESTURES, GESTURES, POINTING, SAFETY_STOP, THRESHOLD } from "../src/lib/gestures";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");

describe("contract with the backend and the design", () => {
  const model = JSON.parse(read("../../configs/live_recognition.json")) as
    { classes: string[]; threshold: number };

  it("lists the model's 19 labels in order, with the same threshold", () => {
    expect(GESTURES.map((g) => g.label)).toEqual(model.classes);
    expect(THRESHOLD).toBe(model.threshold);
  });

  it("uses the same gesture mapping and instant stops as the backend", () => {
    const config = JSON.parse(read("../../configs/gesture_commands.json")) as
      { mapping: Record<string, string | null>; instant_stop: string[] };
    expect(Object.fromEntries(ALL_GESTURES.map((g) => [g.label, g.command]))).toEqual(config.mapping);
    expect([...SAFETY_STOP].sort()).toEqual([...config.instant_stop].sort());
    expect(SAFETY_STOP.has("stop_inverted")).toBe(false);
  });

  it("uses the approved design tokens unchanged", () => {
    expect(read("../src/styles/tokens.css")).toBe(read("../../docs/design/tokens.css"));
  });

  it("has a 21-point drawing for every label", () => {
    expect(Object.keys(SHAPES).sort()).toEqual([...model.classes, ...POINTING.map((g) => g.label)].sort());
    for (const label of model.classes) expect(handPoints(label)).toHaveLength(21);
  });
});
