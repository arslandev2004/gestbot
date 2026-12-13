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

const TOKEN = "secret-token-" + "z".repeat(30);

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

const requests: { url: string; method: string; headers: Record<string, string> }[] = [];

beforeEach(() => {
  FakeSocket.all = [];
  requests.length = 0;
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    const headers = init.headers as Record<string, string>;
    requests.push({ url, method: init.method ?? "GET", headers });
    const ok = headers.Authorization === `Bearer ${TOKEN}`;
    const body = url.endsWith("/robot/stop")
      ? { state: "stopped", latched: true, reason: "stop_button", revision: 1, updated_at: "now", changed: true }
      : ok ? {} : { error: { code: "AUTHENTICATION_FAILED" } };
    return new Response(JSON.stringify(body), { status: ok ? 200 : 401 });
  }));
});

afterEach(async () => {
  await backend.disconnect();
  vi.unstubAllGlobals();
});

async function open() {
  const router = createMemoryRouter(routes, { initialEntries: ["/studio"] });
  render(<RouterProvider router={router} />);
  await screen.findByRole("heading", { level: 1, name: "Live Studio" });
  return userEvent.setup();
}

async function connect(user: ReturnType<typeof userEvent.setup>, token = TOKEN) {
  await user.type(screen.getByLabelText("Access token"), token);
  await user.click(screen.getByRole("button", { name: "Connect" }));
}

describe("live mode", () => {
  it("refuses a wrong token and stays in simulation mode", async () => {
    const user = await open();
    await connect(user, "wrong-token");
    expect(await screen.findByText("That token was not accepted.")).toBeTruthy();
    expect(events()).toHaveLength(0);
    expect(screen.getByText("Simulation mode")).toBeTruthy();
  });

  it("keeps the token out of addresses and storage, and shows live results", async () => {
    const user = await open();
    await connect(user);
    expect(events()[0]?.sent).toEqual([JSON.stringify({ type: "auth", token: TOKEN })]);
    push("system.status", system("running"));
    push("recognition.prediction", { predictions: [prediction("like"), prediction("peace", { prediction_id: "2", handedness: "Right" })] });
    push("performance.metrics", { fps: 14.2, inference_ms: 31.5, processing_ms: 40, latency_ms: 55,
      preview_encode_ms: 6, frames_processed: 100, frames_skipped: 3 });
    expect(screen.getByText("Backend connected")).toBeTruthy();
    expect(screen.getAllByText("14.2")).toHaveLength(2); // camera panel and performance
    expect(screen.getAllByText("31.5 ms").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Disconnect" })).toBeTruthy();
    expect(screen.queryByText("Simulated input")).toBeNull();
    expect(JSON.stringify([localStorage, sessionStorage, location.href, requests.map((r) => r.url),
      FakeSocket.all.map((s) => s.url), document.body.innerHTML])).not.toContain(TOKEN);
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
    expect(screen.getAllByText("Camera state unknown").length).toBeGreaterThan(0);
  });

  it("forgets a token the backend no longer accepts", async () => {
    const user = await open();
    await connect(user);
    push("system.status", system("off"));
    act(() => events()[0]?.onclose?.({ code: 1008 }));
    expect(linkStore.get().state).toBe("off");
    expect(screen.getByText(/no longer valid/)).toBeTruthy();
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
