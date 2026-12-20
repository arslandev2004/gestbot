/* Live mode against a stand-in backend: no server, camera or model. */
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { routes } from "../src/app/router";
import { backend } from "../src/lib/backend/client";
import { initialRobot, linkStore, predictionHistoryStore, robotStore } from "../src/lib/stores/stores";
import type { Prediction, ServerEvent, SessionStatus, SystemStatus } from "../src/types/api";

class FakeSocket {
  static all: FakeSocket[] = [];
  static readonly OPEN = 1;
  readyState = 1;
  sent: string[] = [];
  onopen?: () => void;
  onmessage?: (message: { data: unknown }) => void;
  onclose?: (event: { code: number }) => void;
  constructor(readonly url: string) {
    FakeSocket.all.push(this);
    queueMicrotask(() => this.onopen?.());
  }
  send(text: string) { this.sent.push(text); }
  close() { this.readyState = 3; }
}
const events = () => FakeSocket.all.filter((s) => s.url.endsWith("/ws/events"));

let sequence = 0;
function push(type: ServerEvent["type"], payload: unknown) {
  sequence += 1;
  act(() => events().at(-1)?.onmessage?.({ data: JSON.stringify(
    { event_id: `e${sequence}`, type, timestamp: new Date().toISOString(), schema_version: 1, sequence, payload }) }));
}

const system = (state: SessionStatus["state"]): SystemStatus => ({
  application: "Gestro", backend_ready: true, model: "loaded", camera: "initialized", recognition: "active",
  robot: "idle", sandbox: "available", version: "0.1.0",
  session: { state, stage: null, error: null, width: 640, height: 480 },
});

const prediction = (label: string, more: Partial<Prediction> = {}): Prediction => ({
  prediction_id: `p-${label}`, timestamp: new Date().toISOString(), status: "recognized", label, score: 0.91,
  handedness: "Left", hand_id: 0, accepted: true, rejection_reason: null, ...more,
});

const requests: { url: string; method: string }[] = [];

beforeEach(() => {
  FakeSocket.all = [];
  requests.length = 0;
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    requests.push({ url, method: init.method ?? "GET" });
    const body = url.endsWith("/robot/stop")
      ? { state: "stopped", latched: true, reason: "stop_button", revision: 1, updated_at: "now", changed: true }
      : {};
    return new Response(JSON.stringify(body), { status: 200 });
  }));
});

afterEach(async () => {
  await backend.disconnect();
  vi.unstubAllGlobals();
});

async function open() {
  const router = createMemoryRouter(routes, { initialEntries: ["/studio/deliver"] });
  render(<RouterProvider router={router} />);
  await screen.findByRole("heading", { level: 1, name: "Package Delivery" }, { timeout: 10000 }); // the first open compiles the page
  return userEvent.setup();
}

async function connect(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole("button", { name: "Connect" }));
}

describe("live mode", () => {
  it("stays in simulation mode when the backend is not running", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("refused"); }));
    const user = await open();
    await connect(user);
    expect(await screen.findByText("The backend did not answer. Is it running?")).toBeTruthy();
    expect(events()).toHaveLength(0);
    expect(screen.getByText("Offline demo")).toBeTruthy();
  });

  it("connects without a token and shows live results", async () => {
    const user = await open();
    await connect(user);
    expect(events()[0]?.sent).toEqual([]);
    push("system.status", system("running"));
    push("recognition.prediction", { predictions: [prediction("like"), prediction("peace", { prediction_id: "2", handedness: "Right" })] });
    push("performance.metrics", { fps: 14.2, inference_ms: 31.5, processing_ms: 40, latency_ms: 55,
      preview_encode_ms: 6, frames_processed: 100, frames_skipped: 3 });
    expect(screen.queryByText("Offline demo")).toBeNull(); // connected: one quiet header, no repeated "connected" chips
    expect(screen.getAllByText("Camera on").length).toBeGreaterThan(0);
    expect(screen.getAllByText("14.2")).toHaveLength(2); // camera panel and performance
    expect(screen.getAllByText("31.5 ms").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Disconnect" })).toBeTruthy();
    expect(screen.queryByText("Simulated input")).toBeNull();
  });

  it("shows the dynamic shadow result apart from the static one, with no command", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("running"));
    push("recognition.prediction", { predictions: [prediction("like")] });
    push("recognition.dynamic", {
      shadow: true, command_enabled: false, model: "loaded", route: "dynamic", route_reason: "completed",
      movement: "moving", state: "accepted", class_id: 7, label: "class_07", confidence: 0.83, threshold: 0.647685,
      age_s: 0.4, would_mask_static: true, segments: 1, accepted: 1,
    });
    expect(screen.getByTestId("static-heading").textContent).toContain("Static gesture (E8)");
    expect(screen.getByTestId("dynamic-shadow-badge").textContent).toContain("never moves the robot");
    expect(screen.getByTestId("dynamic-class").textContent).toBe("Class 07");
    expect(screen.getByTestId("dynamic-confidence").textContent).toBe("83%");
    expect(screen.getByTestId("dynamic-route").textContent).toContain("Dynamic gesture");
    expect(screen.getByTestId("gesture").textContent).not.toContain("07"); // the static readout is unchanged
    expect(screen.getByTestId("command").textContent).toBe("None");
    expect(requests.some((r) => r.url.includes("/robot/") && r.method === "POST")).toBe(false);
  });

  it("clears the dynamic result when the session stops", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("running"));
    push("recognition.dynamic", {
      shadow: true, command_enabled: false, model: "unavailable", route: "none", route_reason: null, movement: null,
      state: "unavailable", class_id: null, label: null, confidence: null, threshold: null, age_s: null,
      would_mask_static: false, segments: 0, accepted: 0,
    });
    expect(screen.getByTestId("dynamic-state").textContent).toContain("not available");
    push("system.status", system("off"));
    expect(screen.queryByTestId("dynamic-state")).toBeNull();
  });

  it("shows the measured camera FPS, processing FPS, latency and dropped frames, and nothing when absent", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("running"));
    push("performance.metrics", { fps: 17.9, inference_ms: 31.5, processing_ms: 40, latency_ms: 45.8,
      preview_encode_ms: 6, frames_processed: 100, frames_skipped: 3, camera_fps: 30.6, dropped_percent: 37.1 });
    expect(screen.getByTestId("camera-fps").textContent).toBe("30.6");
    expect(screen.getByTestId("processing-fps").textContent).toBe("17.9");
    expect(screen.getByTestId("latency").textContent).toBe("45.8 ms");
    expect(screen.getByTestId("dropped").textContent).toBe("37.1%");
    push("performance.metrics", { fps: 15, inference_ms: null, processing_ms: null, latency_ms: null,
      preview_encode_ms: null, frames_processed: 120, frames_skipped: 3 }); // an older backend: no new fields
    expect(screen.getByTestId("camera-fps").textContent).toBe("Not measured");
    expect(screen.getByTestId("dropped").textContent).toBe("Not measured");
  });

  it("adds history only when the result changes", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("running"));
    for (const label of ["one", "one", "one", "fist"]) {
      push("recognition.prediction", { predictions: [prediction(label)] });
    }
    expect(predictionHistoryStore.get().map((p) => p.label)).toEqual(["fist", "one"]);
  });

  it("stops through the backend and shows the robot halted when the connection drops", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("running"));
    await user.keyboard("{Control>}.{/Control}");
    expect(requests.some((r) => r.url.endsWith("/api/v1/robot/stop") && r.method === "POST")).toBe(true);
    expect(robotStore.get().state).toBe("stopped");
    act(() => events()[0]?.onclose?.({ code: 1006 }));
    expect(linkStore.get().state).toBe("reconnecting");
    expect(robotStore.get()).toMatchObject({ state: "disconnected", latched: true });
    expect(screen.getAllByText("Reconnecting…").length).toBeGreaterThan(0);
  });

  it("goes back to simulation when the backend refuses the connection", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("off"));
    act(() => events()[0]?.onclose?.({ code: 1008 }));
    expect(linkStore.get().state).toBe("off");
    expect(screen.getByText(/refused the connection/)).toBeTruthy();
  });

  it("explains what the backend decided and sends button commands to it", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("running"));
    push("recognition.prediction", { predictions: [prediction("like")],
      decision: { kind: "holding", message: "Like: hold for Happy", command: "happy", gesture: "like" } });
    push("robot.state", { ...initialRobot, state: "dancing", revision: 3, muted: true, position: { x: 1, y: 0 } });
    expect(screen.getByTestId("command").textContent).toBe("Happy");
    expect(screen.getByTestId("status").textContent).toBe("Like: hold for Happy");
    expect(screen.getByTestId("robot-state").textContent).toBe("Dancing");
    expect(screen.getByTestId("robot-position").dataset.x).toBe("1");
    expect(screen.getByText("Muted")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Pause robot" }));
    expect(requests.some((r) => r.url.endsWith("/api/v1/robot/command") && r.method === "POST")).toBe(true);
  });
});
