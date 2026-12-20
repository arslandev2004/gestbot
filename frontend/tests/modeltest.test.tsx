/* The model test: attempts are scored only from results that arrive after they start. */
import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { attemptsToCsv, judgeDynamic, judgeStatic, type Attempt } from "../src/lib/attempts";
import { backend } from "../src/lib/backend/client";
import { catalogueStore, registryStore, type GestureCatalogue, type GestureRegistry } from "../src/lib/catalogue";
import fixture from "./fixtures_catalogue.json";
import registryFixture from "./fixtures_registry.json";
import { dynamicStore, predictionStore, systemStore } from "../src/lib/stores/stores";
import type { DynamicCapture, DynamicRecognition, Prediction, SystemStatus } from "../src/types/api";

vi.mock("../src/features/studio/Live", () => ({ LiveCameraPanel: () => null }));
import { ModelTest, feedbackFor } from "../src/features/lab/ModelTest";

const TIMING = { countdownSeconds: 2, listenMs: 2000, timeoutMs: 5000, captureSeconds: 2.5 };

const pred = (label: string, score = 0.95, more: Partial<Prediction> = {}): Prediction => ({
  prediction_id: `p-${label}`, timestamp: "", status: "recognized", label, score, handedness: "Right", hand_id: 0,
  accepted: true, rejection_reason: null, ...more,
});
const unsure = (label: string): Prediction => pred(label, 0.5, { status: "uncertain", accepted: false, rejection_reason: "below_threshold" });

const dyn = (state: DynamicRecognition["state"], segments: number, label: string | null = null, confidence: number | null = null): DynamicRecognition => ({
  shadow: true, command_enabled: false, model: "loaded", route: "dynamic", route_reason: null, movement: "stationary",
  state, class_id: label ? Number(label.slice(6)) : null, label, confidence, threshold: 0.647685, age_s: 0.1,
  would_mask_static: false, segments, accepted: 0,
});

const running = { session: { state: "running", stage: null, error: null, width: 640, height: 480 } } as SystemStatus;

let fetchSpy: ReturnType<typeof vi.fn>;
beforeEach(() => {
  vi.useFakeTimers();
  fetchSpy = vi.fn();
  vi.stubGlobal("fetch", fetchSpy);
  systemStore.set(running);
  vi.spyOn(backend, "dynamicCatalogue").mockResolvedValue(fixture as unknown as GestureCatalogue);
  vi.spyOn(backend, "gestureRegistry").mockResolvedValue(registryFixture as unknown as GestureRegistry);
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  predictionStore.reset();
  dynamicStore.reset();
  systemStore.reset();
  catalogueStore.set({ status: "idle", catalogue: null });
  registryStore.set({ status: "idle", registry: null });
});

const advance = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });
const pick = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
const start = () => fireEvent.click(screen.getByRole("button", { name: /Start test/ }));

describe("scoring", () => {
  it("static: majority of accepted frames; below-threshold frames are a rejection, not a wrong answer", () => {
    expect(judgeStatic("fist", [[pred("fist")], [pred("fist")], [pred("palm")]])).toMatchObject({ predicted: "fist", outcome: "correct" });
    expect(judgeStatic("fist", [[pred("palm")]])).toMatchObject({ predicted: "palm", outcome: "incorrect" });
    expect(judgeStatic("fist", [[unsure("fist")], [unsure("palm")]])).toMatchObject({ predicted: null, outcome: "rejected" });
    expect(judgeStatic("fist", [])).toMatchObject({ outcome: "no_result" });
  });
  it("dynamic: accepted class is scored, low confidence is a rejection, nothing in time is no result", () => {
    expect(judgeDynamic("class_09", dyn("accepted", 1, "class_09", 0.8))).toMatchObject({ outcome: "correct" });
    expect(judgeDynamic("class_09", dyn("accepted", 1, "class_04", 0.8))).toMatchObject({ outcome: "incorrect", predicted: "class_04" });
    expect(judgeDynamic("class_09", dyn("low_confidence", 1, null, 0.4))).toMatchObject({ outcome: "rejected", predicted: null, confidence: 0.4 });
    expect(judgeDynamic("class_09", null)).toMatchObject({ outcome: "no_result" });
  });
  it("CSV has a header, quotes commas and neutralises spreadsheet formulas", () => {
    const attempt: Attempt = { id: 1, time: "2026-12-18T00:00:00Z", model: "static_e8", expected: "=cmd", predicted: "a,b", confidence: 0.91234,
      outcome: "correct", status: "recognized", detail: 'say "hi"', seconds: 2.5 };
    const lines = attemptsToCsv([attempt]).trim().split("\r\n");
    expect(lines[0]).toBe("attempt,time,model,expected,predicted,confidence,outcome,status,detail,seconds");
    expect(lines[1]).toBe('1,2026-12-18T00:00:00Z,static_e8,\'=cmd,"a,b",0.9123,correct,recognized,"say ""hi""",2.50');
  });
});

describe("the test never scores an earlier gesture", () => {
  it("static: a prediction from before Start, or from the first instant after Go, is ignored", () => {
    predictionStore.set([pred("like")]); // what was on screen before the test
    render(<ModelTest timing={TIMING} />);
    pick("Gesture you will perform", "fist");
    start();
    advance(1000);
    expect(screen.getByTestId("test-phase").textContent).toContain("Get ready");
    predictionStore.set([pred("like")]); // arrives during the countdown: still ignored
    advance(1000);
    expect(screen.getByTestId("test-phase").textContent).toContain("Hold the gesture");
    predictionStore.set([pred("like", 0.99)]); // the instant after Go: may belong to the old gesture
    advance(400);
    predictionStore.set([pred("fist", 0.9)]);
    advance(300);
    predictionStore.set([pred("fist", 0.88)]);
    advance(2000);
    expect(screen.getByTestId("last-predicted").textContent).toBe("fist");
    expect(screen.getAllByText("Correct").length).toBeGreaterThan(0);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("static: only below-threshold results are shown as rejected", () => {
    render(<ModelTest timing={TIMING} />);
    start(); advance(2000); advance(400);
    predictionStore.set([unsure("palm")]);
    advance(2000);
    expect(screen.getAllByText("Rejected").length).toBeGreaterThan(0);
    expect(screen.getByTestId("last-predicted").textContent).toBe("none");
  });

  const withCapture = (capture: DynamicCapture | null): DynamicRecognition => ({ ...dyn("idle", 0), capture });
  const done = (id: number, state: DynamicRecognition["state"], label: string | null, confidence: number | null): DynamicCapture =>
    ({ id, phase: "done", seconds: 2.5, state, label, confidence, class_id: null, frames: 70, hand_frames: 60, window_ms: 1100 });

  it("dynamic: an earlier capture result is never scored; only the one this attempt asked for", async () => {
    const request = vi.spyOn(backend, "startDynamicCapture").mockResolvedValue({ id: 7 });
    dynamicStore.set(withCapture(done(6, "accepted", "class_05", 0.9))); // the previous attempt's answer
    render(<ModelTest timing={TIMING} />);
    fireEvent.change(screen.getByLabelText("Model"), { target: { value: "dynamic_svm" } });
    pick("Gesture you will perform", "class_09");
    start();
    await act(async () => { vi.advanceTimersByTime(2000); });
    expect(request).toHaveBeenCalledWith(2.5);
    expect(screen.queryByTestId("last-attempt")).toBeNull(); // id 6 is not this attempt
    act(() => dynamicStore.set(withCapture({ id: 7, phase: "recording", seconds: 2.5 })));
    expect(screen.getByTestId("test-phase").textContent).toContain("Recording");
    act(() => dynamicStore.set(withCapture(done(6, "accepted", "class_05", 0.9)))); // a late event of the old one
    expect(screen.queryByTestId("last-attempt")).toBeNull();
    act(() => dynamicStore.set(withCapture(done(7, "accepted", "class_09", 0.81))));
    expect(screen.getByTestId("last-predicted").textContent).toBe("class_09");
    expect(screen.getAllByText("Correct").length).toBeGreaterThan(0);
    expect(fetchSpy).not.toHaveBeenCalled(); // shadow mode: nothing was sent to the robot
    await act(async () => { await Promise.resolve(); });
    expect(screen.getByTestId("predicted-name").textContent).toBe("Confirm (tap)");
    expect(screen.getByTestId("expected-name").textContent).toBe("Confirm (tap)");
    expect(screen.getByTestId("matches").textContent).toBe("Yes");
    expect(screen.getByTestId("accepted").textContent).toContain("0.647685");
    expect(screen.getByTestId("feedback").textContent).toContain("Correct gesture recognised");
    expect(screen.getByRole("button", { name: /Try again/ })).toBeTruthy();
    expect(screen.getByTestId("svm-explainer").textContent).toContain("not accuracy");
  });

  it("dynamic: a below-threshold capture is a rejection and a failed request is no result", async () => {
    const request = vi.spyOn(backend, "startDynamicCapture").mockResolvedValue({ id: 3 });
    dynamicStore.set(withCapture(null));
    render(<ModelTest timing={TIMING} />);
    fireEvent.change(screen.getByLabelText("Model"), { target: { value: "dynamic_svm" } });
    start();
    await act(async () => { vi.advanceTimersByTime(2000); });
    act(() => dynamicStore.set(withCapture(done(3, "low_confidence", null, 0.41))));
    expect(screen.getAllByText("Rejected").length).toBeGreaterThan(0);
    expect(screen.getByTestId("last-predicted").textContent).toBe("none");
    expect(screen.getByTestId("feedback").textContent).toContain("Confidence too low");
    expect(screen.getByTestId("matches").textContent).toBe("No");
    request.mockRejectedValue(new Error("Start the camera first."));
    start();
    await act(async () => { vi.advanceTimersByTime(2000); });
    expect(screen.getAllByText("No result").length).toBeGreaterThan(0);
  });

  it("dynamic: times out with no result, and Reset clears the history", async () => {
    vi.spyOn(backend, "startDynamicCapture").mockResolvedValue({ id: 9 });
    dynamicStore.set(withCapture(null));
    render(<ModelTest timing={TIMING} />);
    fireEvent.change(screen.getByLabelText("Model"), { target: { value: "dynamic_svm" } });
    start();
    await act(async () => { vi.advanceTimersByTime(2000); });
    await act(async () => { vi.advanceTimersByTime(5000); });
    expect(screen.getAllByText("No result").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /Export CSV/ }).hasAttribute("disabled")).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: /Reset/ }));
    expect(screen.getByText("Nothing recorded yet.")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Export CSV/ }).hasAttribute("disabled")).toBe(true);
  });

  it("cannot start without a running camera", () => {
    systemStore.reset();
    render(<ModelTest timing={TIMING} />);
    expect(screen.getByRole("button", { name: /Start test/ }).hasAttribute("disabled")).toBe(true);
  });
});

describe("feedback wording", () => {
  const base = { id: 1, time: "", model: "dynamic_svm", expected: "class_12", seconds: 1 } as const;
  const cat = fixture as unknown as GestureCatalogue;
  it("covers correct, different, low confidence, no hand and no stable prediction", () => {
    const f = (o: Partial<Attempt>) => feedbackFor({ ...base, predicted: null, confidence: null, outcome: "rejected", status: "", detail: "", ...o } as Attempt, cat);
    expect(f({ outcome: "correct", predicted: "class_12" })).toContain("Correct gesture recognised: Greet (wave)");
    expect(f({ outcome: "incorrect", predicted: "class_23" })).toContain("A different gesture was detected: Celebrate (pulse)");
    expect(f({ status: "low_confidence" })).toContain("Confidence too low");
    expect(f({ outcome: "rejected", status: "insufficient_data" })).toContain("No hand detected");
    expect(f({ outcome: "no_result", status: "timeout" })).toContain("No stable prediction");
  });
});

describe("robot interaction testing (opt-in)", () => {
  const withCapture = (capture: DynamicCapture | null): DynamicRecognition => ({ ...dyn("idle", 0), capture });
  const done = (id: number, command: DynamicCapture["command"]): DynamicCapture => ({
    id, phase: "done", seconds: 2.5, state: "accepted", label: "class_12", class_id: 12, confidence: 0.9, command });
  async function openRobot() {
    dynamicStore.set(withCapture(null));
    render(<ModelTest timing={TIMING} />);
    fireEvent.change(screen.getByLabelText("Model"), { target: { value: "robot_interaction" } });
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
  }

  it("lists only gestures with a supported, reliable mapping and previews the command safely", async () => {
    await openRobot();
    const options = [...screen.getByLabelText("Gesture you will perform").querySelectorAll("option")].map((o) => o.textContent);
    expect(options.length).toBeGreaterThan(0);
    expect(options.every((t) => t?.includes("→"))).toBe(true);
    expect(options.some((t) => /Greet \(wave\) → Say hello/.test(t ?? ""))).toBe(true);
    expect(options.some((t) => /Raise Arms|Turn Right/.test(t ?? ""))).toBe(false); // no robot action / held back
    expect(screen.getByTestId("command-preview").textContent).toContain("Say hello");
    expect(screen.getByTestId("command-preview").textContent).toContain("Proposed (not enabled)");
    expect((screen.getByRole("switch") as HTMLElement).getAttribute("aria-checked")).toBe("false"); // off by default
  });

  it("without opting in nothing is sent: the result says so; the backend was never asked to enable", async () => {
    const enable = vi.spyOn(backend, "setDynamicInteraction").mockResolvedValue({ enabled: true, classes: [12] });
    vi.spyOn(backend, "startDynamicCapture").mockResolvedValue({ id: 1 });
    await openRobot();
    start();
    await act(async () => { vi.advanceTimersByTime(2000); });
    act(() => dynamicStore.set(withCapture(done(1, { executed: false, action: null, reason: "Dynamic commands are off, so the robot was not moved." }))));
    expect(screen.getByTestId("robot-response").textContent).toContain("Not sent to the robot");
    expect(enable).not.toHaveBeenCalled();
  });

  it("opting in asks the backend for exactly this class, shows the executed command, and switches off when leaving", async () => {
    const enable = vi.spyOn(backend, "setDynamicInteraction").mockResolvedValue({ enabled: true, classes: [12] });
    vi.spyOn(backend, "startDynamicCapture").mockResolvedValue({ id: 2 });
    await openRobot();
    await act(async () => { fireEvent.click(screen.getByRole("switch")); });
    expect(enable).toHaveBeenCalledWith(true, [12]);
    start();
    await act(async () => { vi.advanceTimersByTime(2000); });
    act(() => dynamicStore.set(withCapture(done(2, { executed: true, action: "greet", reason: "Say hello" }))));
    expect(screen.getByTestId("robot-response").textContent).toContain("Sent to the robot: Say hello");
    fireEvent.change(screen.getByLabelText("Model"), { target: { value: "static_e8" } });
    expect(enable).toHaveBeenLastCalledWith(false, []);
  });

  it("a refused opt-in leaves the switch off", async () => {
    vi.spyOn(backend, "setDynamicInteraction").mockRejectedValue(new Error("Start the camera first."));
    await openRobot();
    await act(async () => { fireEvent.click(screen.getByRole("switch")); });
    expect((screen.getByRole("switch") as HTMLElement).getAttribute("aria-checked")).toBe("false");
  });
});
