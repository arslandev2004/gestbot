/* The Testing Lab against a stand-in backend: no server, camera or model. */
import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { routes } from "../src/app/router";
import { backend } from "../src/lib/backend/client";
import { ALL_GESTURES } from "../src/lib/gestures";
import { linkStore, robotStore } from "../src/lib/stores/stores";
import type { GuidedState, LabTrial, Summary } from "../src/types/lab";

const SLOW = { timeout: 12000 };
const sent: { method: string; path: string; body: unknown }[] = [];
let guided: GuidedState;
let summary: Partial<Summary>;

const trial: LabTrial = {
  number: 1, repetition: 1, kind: "gesture", title: "like - RIGHT hand", expected: ["like"],
  requested_hand: "Right", status: "valid", exclusion_reason: null, verdict: "incorrect",
  predicted: "peace", score: 0.91, frames: 60, commands: [{ command: "celebrate", accepted: true }],
  command_success: false, command_latency_ms: null, stability: 0.9, fps: 20,
};

const base = (): GuidedState => ({
  phase: "none", paused: false, notice: null, index: 0, total: 0, remaining_s: null, duration_s: null,
  session: null, trial: null, results: [],
});

const running = (phase: GuidedState["phase"]): GuidedState => ({
  ...base(), phase, total: 36, session: { session_id: "s", participant: "P01", purpose: "development" },
  trial: { kind: "gesture", title: "like - RIGHT hand", instruction: "thumb pointing up", expected: ["like"],
    hand: "Right", repetition: 1 },
});

beforeEach(() => {
  sent.length = 0;
  guided = base();
  summary = {};
  vi.stubGlobal("WebSocket", class {
    readyState = 0;
    onopen?: () => void;
    send() {}
    close() {}
  });
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
    const path = url.split("/api/v1")[1] ?? "";
    sent.push({ method: init.method ?? "GET", path, body: init.body ? JSON.parse(String(init.body)) : null });
    const body = path.startsWith("/lab/guided") ? guided : path.startsWith("/lab/results") ? summary
      : path === "/lab/dataset" ? { status: "idle", done: 0, total: 0, partition: null, rows: [], summary: null, error: null }
        : {};
    return new Response(JSON.stringify(body), { status: 200 });
  }));
});

afterEach(async () => {
  await backend.disconnect();
  vi.unstubAllGlobals();
});

const LAB_URL: Record<string, string> = { guided: "/practice?section=guided", results: "/practice?section=results" };

async function open(mode: string, connected = true) {
  if (connected) {
    await backend.connect();
    act(() => linkStore.set({ state: "connected", error: null }));
  }
  const router = createMemoryRouter(routes, { initialEntries: [LAB_URL[mode] ?? `/practice?section=advanced&mode=${mode}`] });
  render(<RouterProvider router={router} />);
  await screen.findByRole("heading", { level: 1, name: "Practice Lab" }, SLOW);
  return userEvent.setup();
}

describe("testing lab", () => {
  it("offers every gesture action without recognition and runs one", async () => {
    const user = await open("manual", false);
    const actions = ALL_GESTURES.filter((g) => g.command);
    expect(actions).toHaveLength(6);
    for (const g of actions) {
      expect(screen.getByRole("button", { name: new RegExp(`Gesture: ${g.name.replace(/[()]/g, "\\$&")}$`) }))
        .toBeTruthy();
    }
    await user.click(screen.getByRole("button", { name: /Go forward\s*Gesture: Like/ }));
    expect(robotStore.get().state).toBe("moving");
    await user.click(screen.getByRole("button", { name: /Stop\s*Gesture: Stop$/ }));
    expect(robotStore.get().state).toBe("stopped");
  }, 30_000);

  it("needs the backend for guided testing", async () => {
    await open("guided", false);
    expect(screen.getByText("Connect to the backend first")).toBeTruthy();
  });

  it("creates a session from the setup form", async () => {
    const user = await open("guided");
    await user.click(await screen.findByRole("button", { name: "Create session" }, SLOW));
    const post = sent.find((r) => r.method === "POST" && r.path === "/lab/guided");
    expect(post?.body).toMatchObject({ participant: "P01", purpose: "development", hands: "both",
      repetitions: 2, gestures: [], shuffle: true, include_reliability: false });
  }, 30_000);

  it("shows no prediction while recording", async () => {
    guided = { ...running("recording"), remaining_s: 2, duration_s: 3 };
    await open("guided");
    expect(await screen.findByText("Hold it: 2.0 s", {}, SLOW)).toBeTruthy();
    expect(screen.queryByTestId("gesture")).toBeNull();
    expect(screen.getByText("Nothing confirmed yet.")).toBeTruthy();
  }, 30_000);

  it("excludes a trial only with a documented reason", async () => {
    guided = running("confirm");
    const user = await open("guided");
    await user.click(await screen.findByRole("button", { name: "No, there was a procedural error" }, SLOW));
    await user.selectOptions(screen.getByLabelText("Documented reason"), "other");
    expect(screen.getByRole("button", { name: "Exclude and repeat the trial" })).toHaveProperty("disabled", true);
    await user.type(screen.getByLabelText("Note"), "phone rang");
    await user.click(screen.getByRole("button", { name: "Exclude and repeat the trial" }));
    expect(sent.find((r) => r.path === "/lab/guided/confirm")?.body)
      .toEqual({ performed: false, reason: "other", note: "phone rang" });
  }, 30_000);

  it("shows expected against predicted once confirmed", async () => {
    guided = { ...running("ready"), results: [trial] };
    await open("guided");
    const table = await screen.findByRole("table", { name: "Confirmed trials of this session" }, SLOW);
    expect(within(table).getByText("Peace")).toBeTruthy();
    expect(within(table).getByText("Incorrect")).toBeTruthy();
  }, 30_000);

  it("cannot choose the test set for a dataset run", async () => {
    await open("dataset");
    const choice = await screen.findByLabelText("Images from", {}, SLOW);
    expect([...choice.querySelectorAll("option")].map((o) => o.value)).toEqual(["validation", "train"]);
  }, 30_000);

  it("shows no figures before anything is measured", async () => {
    const counts = { trials: 0 } as Summary["gestures"];
    summary = { valid_trials: 0, sessions: 0, gestures: counts, excluded: {} };
    await open("results");
    expect(await screen.findByText("No development trials yet", {}, SLOW)).toBeTruthy();
    expect(screen.queryByText("Accuracy by gesture")).toBeNull();
    expect(screen.getByRole("button", { name: "Export CSV" })).toHaveProperty("disabled", true);
  }, 30_000);
});
