import { describe, expect, it } from "vitest";
import { diagnose } from "../src/features/lab/diagnosis";
import type { DynamicCapture } from "../src/types/api";

const capture = (over: Partial<DynamicCapture>, d: Partial<NonNullable<DynamicCapture["diagnostics"]>> = {}): DynamicCapture => ({
  id: 1, phase: "done", seconds: 3, state: "rejected", label: null, confidence: 0.5,
  diagnostics: { processing_fps: 12, frames: 36, hand_frames: 30, hand_share: 0.83, hand_span_ms: 1500, gap_median_ms: 80, gap_max_ms: 120,
    handedness: { Right: 30 }, wrist_dx: -0.2, whole_sequence: null, live_detections: [], ...d }, ...over }) as DynamicCapture;

describe("diagnosis", () => {
  it("separates a controlled success from a live miss", () => {
    const f = diagnose("class_03", capture({ state: "accepted", label: "class_03", confidence: 0.9 }));
    expect(f.some((x) => x.level === "problem" && x.text.includes("segmentation"))).toBe(true);
  });
  it("reports speed, confidence and what it will not judge", () => {
    const f = diagnose("class_03", capture({}, { processing_fps: 5 }));
    expect(f.find((x) => x.text.includes("below the 8"))?.level).toBe("problem");
    expect(f.some((x) => x.text.includes("Rejected by confidence"))).toBe(true);
    expect(f.some((x) => x.text.includes("toward the image left"))).toBe(true);
  });
  it("says nothing without measurements", () => {
    expect(diagnose("class_03", { id: 1, phase: "done", seconds: 3 })).toEqual([]);
  });
});
