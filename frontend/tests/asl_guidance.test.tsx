/* What the person is told in the ASL context: one flow (get ready, sign, wait, result, rest), the same text on the
   camera and in the panel, and a plain reason with a next step whenever something does not work. */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AslGuidanceCard } from "../src/features/academy/AslGuidanceCard";
import { deriveAslGuidance, explainError, REST_MS, type GuidanceInput } from "../src/features/academy/aslGuidance";
import { aslOverlay } from "../src/features/studio/CameraStatus";
import type { AslResult, AslRuntime } from "../src/types/api";

const result = (o: Partial<AslResult> = {}): AslResult => ({ status: "accepted", reason: null, id: "hello", confidence: 0.82, top: [],
  duration_ms: 1200, frames: 30, inference_ms: 60, threshold: 0.5, ...o });
const runtime = (o: Partial<AslRuntime> = {}): AslRuntime => ({ active: true, state: "ready", phase: "waiting", error: null, hand_gestures_paused: true,
  threshold: 0.5, last: null, segments: 0, accepted: 0, rejected_low_confidence: 0, rejected_too_short: 0, processing_fps: 10, extract_ms: 90,
  inference_ms: 60, max_frame_gap_ms: 200, ...o });
const guide = (o: Partial<GuidanceInput> = {}) => deriveAslGuidance({ running: true, runtime: runtime(), resultAt: 0, startedAt: 0, now: 100_000, ...o });

describe("ASL guidance flow", () => {
  it("asks for the camera first", () => {
    const g = guide({ running: false, runtime: null });
    expect(g).toMatchObject({ stage: "camera_off", step: 0 });
    expect(g.instruction).toMatch(/Start camera/);
  });
  it("says wait while ASL is switching on or loading, and shows how long it has been", () => {
    expect(guide({ runtime: null })).toMatchObject({ stage: "switching", busy: true });
    const g = guide({ runtime: runtime({ state: "starting" }), startedAt: 88_000 });
    expect(g).toMatchObject({ stage: "starting", busy: true, step: 0 });
    expect(g.instruction).toMatch(/wait/i);
    expect(g.detail).toBe("Loading the sign model… 12 s");
    expect(guide({ runtime: runtime({ state: "starting" }), startedAt: 60_000 }).help).toMatch(/taking a while/);
  });
  it("tells the person to raise a hand when ready, to lower the hands while signing, and to wait while deciding", () => {
    expect(guide()).toMatchObject({ stage: "ready", step: 0, tone: "info" });
    expect(guide({ runtime: runtime({ phase: "signing" }) })).toMatchObject({ stage: "signing", step: 1, tone: "warning", busy: false });
    expect(guide({ runtime: runtime({ phase: "signing" }) }).instruction).toMatch(/Lower your hands/);
    expect(guide({ runtime: runtime({ phase: "deciding" }) })).toMatchObject({ stage: "deciding", step: 2, busy: true });
  });
  it("shows the word, then a rest that counts down, then is ready again", () => {
    const last = result();
    const heard = guide({ runtime: runtime({ last }), resultAt: 99_000 });
    expect(heard).toMatchObject({ stage: "heard", tone: "ok", step: 3, detail: "Hello · 82%" });
    expect(heard.instruction).toMatch(/rest/i);
    expect(heard.chip).toBe("Rest 2 s");
    expect(heard.restLeftMs).toBe(REST_MS - 1000);
    const later = guide({ runtime: runtime({ last }), resultAt: 99_000, now: 99_000 + REST_MS + 1 });
    expect(later).toMatchObject({ stage: "ready", restLeftMs: 0 });
    expect(later.detail).toBe("Last word: Hello (82%)");
  });
  it("never counts a negative rest when the clock is a tick behind", () => {
    expect(guide({ runtime: runtime({ last: result() }), resultAt: 100_200 }).restLeftMs).toBe(REST_MS);
  });
  it("starts signing again at once even during the rest", () => {
    expect(guide({ runtime: runtime({ last: result(), phase: "signing" }), resultAt: 99_900 }).stage).toBe("signing");
  });
});

describe("ASL guidance when a sign is not accepted: a reason and a next step", () => {
  const retry = (last: AslResult) => guide({ runtime: runtime({ last }), resultAt: 99_500 });
  it("too short", () => {
    const g = retry(result({ status: "rejected", reason: "too_short", id: null, confidence: null }));
    expect(g).toMatchObject({ stage: "retry", tone: "warning", title: "That was too short" });
    expect(g.instruction).toMatch(/one second/);
  });
  it("not sure, with the best guess", () => {
    const g = retry(result({ status: "rejected", reason: "low_confidence", id: "go", confidence: 0.31, top: [{ id: "go", confidence: 0.31 }] }));
    expect(g.title).toMatch(/Not sure/);
    expect(g.detail).toBe("Best guess: Go (31%)");
    expect(g.help).toMatch(/light/);
  });
  it("hands not seen", () => {
    expect(retry(result({ status: "rejected", reason: "no_usable_landmarks", id: null })).title).toMatch(/couldn't see/);
  });
});

describe("ASL guidance when something is wrong", () => {
  it("explains a missing engine in plain words, offers Try again and keeps the raw text for details", () => {
    const raw = "FileNotFoundError: ...\\experiments\\asl_pretrained\\.venv\\Lib\\site-packages";
    const g = guide({ runtime: runtime({ active: false, state: "error", error: raw }) });
    expect(g).toMatchObject({ stage: "error", tone: "error", canRetry: true, step: -1, technical: raw });
    expect(g.instruction).toMatch(/not installed/);
    expect(explainError("something else")).toMatch(/Try again/);
    expect(explainError("sandbox refused")).toMatch(/sandbox/);
  });
  it("warns when the camera loop is too slow, without blocking", () => {
    const g = guide({ runtime: runtime({ processing_fps: 3.2 }) });
    expect(g.stage).toBe("ready");
    expect(g.hint).toMatch(/slowly/);
    expect(guide().hint).toBeUndefined();
  });
});

describe("the camera caption is one short line with a timer", () => {
  it("shows the loading time in the caption so the person knows what is happening", () => {
    const loading = aslOverlay(guide({ runtime: runtime({ state: "starting" }), startedAt: 91_000 }));
    expect(loading).toMatchObject({ detail: "Loading the sign model. Please wait", chip: "9 s", busy: true });
  });
  it("has a short caption for every state, never a long sentence", () => {
    const states = [guide(), guide({ runtime: runtime({ phase: "signing" }) }), guide({ runtime: runtime({ phase: "deciding" }) }),
      guide({ runtime: runtime({ last: result() }), resultAt: 99_000 }),
      guide({ runtime: runtime({ last: result({ status: "rejected", reason: "low_confidence", id: "go", top: [{ id: "go", confidence: 0.3 }] }) }), resultAt: 99_000 }),
      guide({ runtime: runtime({ active: false, state: "error", error: "x" }) }), guide({ runtime: null })];
    for (const g of states) expect(g.caption.length, g.caption).toBeLessThanOrEqual(45);
  });
  it("uses the guidance caption and timer", () => {
    const g = guide({ runtime: runtime({ last: result() }), resultAt: 99_000 });
    expect(aslOverlay(g)).toMatchObject({ tone: "ok", title: "", detail: "Heard: Hello · 82%", chip: "Rest 2 s" });
    expect(aslOverlay(guide({ runtime: runtime({ active: false, state: "error", error: "x" }) })).tone).toBe("warning");
  });
});

describe("AslGuidanceCard", () => {
  it("marks the current step, announces politely and shows the instruction", () => {
    render(<AslGuidanceCard guidance={guide({ runtime: runtime({ phase: "signing" }) })} onRetry={() => undefined} />);
    expect(screen.getByTestId("asl-step-1").getAttribute("aria-current")).toBe("step");
    expect(screen.getByTestId("asl-step-0").getAttribute("aria-current")).toBeNull();
    expect(screen.getByRole("status").getAttribute("aria-live")).toBe("polite");
    expect(screen.getByTestId("asl-guidance-instruction").textContent).toMatch(/Lower your hands/);
  });
  it("shows a rest bar after a result", () => {
    render(<AslGuidanceCard guidance={guide({ runtime: runtime({ last: result() }), resultAt: 99_000 })} onRetry={() => undefined} />);
    expect(screen.getByRole("progressbar", { name: /rest/i })).toBeTruthy();
    expect(screen.getByTestId("asl-guidance-chip").textContent).toBe("Rest 2 s");
  });
  it("offers Try again only when something failed", () => {
    const onRetry = vi.fn();
    const { rerender } = render(<AslGuidanceCard guidance={guide()} onRetry={onRetry} />);
    expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
    rerender(<AslGuidanceCard guidance={guide({ runtime: runtime({ active: false, state: "error", error: "boom" }) })} onRetry={onRetry} />);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Technical details")).toBeTruthy();
  });
});
