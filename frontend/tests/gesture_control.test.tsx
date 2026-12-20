import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { backend } from "../src/lib/backend/client";
import { GestureControlPanel, derivePhase, interactionStore } from "../src/features/studio/GestureControl";
import { decisionStore, dynamicStore, initialRobot, linkStore, robotStore } from "../src/lib/stores/stores";
import type { DynamicRecognition, Interaction, LastAction, MissionStatus } from "../src/types/api";

const interaction = (c: Partial<Interaction> = {}): Interaction => ({ mode: "mission", sources: "hybrid", dynamic: false, swap_directions: false,
  direction_space: "raw_camera_image", executed: 0, static_overrides: { fist: "pickup", ok: "deliver", call: "return_depot" }, dynamic_map: {}, dynamic_status: "experimental",
  threshold: 0.65, last: null, ...c });
const mission = (c: Partial<MissionStatus> = {}) => ({ state: "navigate_to_pickup", package: "at_pickup", objective: "", commands: 0, blocked: 0, started_at: null,
  finished_at: null, elapsed_s: null, can_pickup: false, can_deliver: false, pickup: { x: -2, y: 2 }, delivery: { x: 2, y: -2 }, pickup_radius: 1, grid: 2, obstacles: [], last_event: null, ...c }) as MissionStatus;
const act1 = (c: Partial<LastAction>): LastAction => ({ command: "forward", source: "gesture", gesture: "one", accepted: true, message: "Moving one step right", at: new Date().toISOString(), ...c });

afterEach(() => { vi.restoreAllMocks(); interactionStore.set(null); robotStore.set(initialRobot); dynamicStore.set(null); decisionStore.set(null); linkStore.reset(); });

const ALL = ["forward", "backward", "left", "right", "around", "pickup", "deliver", "depot", "stop"];
const available = (id: string) => screen.getByTestId(`guide-${id}`).dataset.available === "true";

describe("the Package Delivery guide shows every action and when it can work", () => {
  it("lists all nine actions, each with a hand picture, an instruction and its availability", () => {
    set(mission(), interaction());
    render(<GestureControlPanel />);
    for (const id of ALL) {
      const row = screen.getByTestId(`guide-${id}`);
      expect(row.querySelector("svg[data-label]")).toBeTruthy();
      expect(screen.getByTestId(`guide-${id}-when`).textContent).toBeTruthy();
    }
    expect(screen.getByTestId("guide-right").querySelectorAll("svg[data-label]")).toHaveLength(2); // two fingers, apart or together
    expect(screen.getByTestId("guide-stop").textContent).toContain("Emergency STOP");
  });
  it("offers pickup only in the pickup zone and highlights it there", () => {
    set(mission(), interaction());
    render(<GestureControlPanel />);
    expect(available("pickup")).toBe(false);
    expect(screen.getByTestId("guide-pickup-when").textContent).toContain("teal pickup zone");
    expect(available("forward")).toBe(true);
    set(mission({ can_pickup: true }), interaction());
    expect(available("pickup")).toBe(true);
    expect(screen.getByTestId("guide-pickup").dataset.highlight).toBe("true");
  });
  it("offers delivery only at the destination while carrying, and return to depot only when not carrying", () => {
    set(mission({ package: "on_robot", state: "transporting", destination: 2 }), interaction());
    render(<GestureControlPanel />);
    expect(available("deliver")).toBe(false);
    expect(screen.getByTestId("guide-deliver-when").textContent).toContain("house 2");
    expect(available("depot")).toBe(false);
    expect(screen.getByTestId("guide-depot-when").textContent).toContain("Deliver the package first");
    set(mission({ package: "on_robot", can_deliver: true }), interaction());
    expect(available("deliver")).toBe(true);
    expect(screen.getByTestId("guide-deliver").dataset.highlight).toBe("true");
    set(mission({ package: "delivered", state: "delivery_completed", can_return: true }), interaction());
    expect(available("depot")).toBe(true);
    expect(screen.getByTestId("guide-depot").dataset.highlight).toBe("true");
    expect(available("deliver")).toBe(false);
  });
  it("greys everything but STOP while the robot is stopped, and says how to continue", () => {
    set(mission(), interaction());
    act(() => robotStore.set({ ...robotStore.get(), state: "stopped", latched: true }));
    render(<GestureControlPanel />);
    for (const id of ALL.filter((x) => x !== "stop")) expect(available(id)).toBe(false);
    expect(available("stop")).toBe(true);
    expect(screen.getByTestId("guide-forward-when").textContent).toContain("Resume robot");
  });
  it("tells a person the gestures are off and can switch them on again", async () => {
    const send = vi.spyOn(backend, "interaction").mockResolvedValue(interaction());
    act(() => linkStore.set({ state: "connected", error: null }));
    set(mission(), interaction({ mode: "standard" }));
    render(<GestureControlPanel />);
    fireEvent.click(screen.getByText("Turn them on"));
    expect(send).toHaveBeenLastCalledWith({ mode: "mission" });
  });
});

function set(m: MissionStatus, i: Interaction) {
  act(() => {
    robotStore.set({ ...robotStore.get(), mission: m, revision: robotStore.get().revision + 1 });
    dynamicStore.set({ interaction: i } as unknown as DynamicRecognition);
    interactionStore.set(i);
  });
}

describe("recognition feedback", () => {
  const base = { latched: false, action: null, last: null, decision: null, get now() { return Date.now(); } }; // read at use, not at collection
  it("goes waiting, recognising, accepted, executing, rejected, ready", () => {
    expect(derivePhase(base).key).toBe("waiting");
    expect(derivePhase({ ...base, decision: { kind: "holding", message: "Index: hold", command: "forward", gesture: "one" } }).key).toBe("recognizing");
    const ok = derivePhase({ ...base, last: act1({}) });
    expect(ok).toMatchObject({ key: "accepted", title: "Command accepted: Go forward" });
    expect(derivePhase({ ...base, last: act1({}), action: "forward" }).key).toBe("executing");
    const no = derivePhase({ ...base, last: act1({ command: "pickup", accepted: false, message: "Too far from the package." }) });
    expect(no).toMatchObject({ key: "rejected", detail: "Too far from the package.", title: "Command rejected: Pick up" });
    expect(derivePhase({ ...base, last: act1({ at: new Date(Date.now() - 9000).toISOString() }) }).key).toBe("waiting");
    expect(derivePhase({ ...base, latched: true }).key).toBe("stopped");
  });
  it("shows the meaningful command, not a class number", () => {
    const p = derivePhase({ ...base, last: act1({ source: "dynamic_gesture", gesture: "class_03", command: "forward" }) });
    expect(p.title).toBe("Command accepted: Go forward");
    expect(p.title).not.toContain("class");
  });
  it("ignores button presses, which the controls already acknowledge", () => {
    expect(derivePhase({ ...base, last: act1({ source: "button" }) }).key).toBe("waiting");
  });
});

describe("gesture control settings", () => {
  it("switches the mission profile and the experimental dynamic mode through the backend", async () => {
    const send = vi.spyOn(backend, "interaction").mockResolvedValue(interaction({ mode: "standard" }));
    render(<GestureControlPanel />);
    await act(async () => { await Promise.resolve(); });
    const mode = screen.getByRole("checkbox", { name: /Package Delivery gestures/ });
    fireEvent.click(mode);
    expect(send).toHaveBeenLastCalledWith({ mode: "mission" });
    const dynamic = screen.getByRole("checkbox", { name: /Dynamic commands/ }) as HTMLInputElement;
    expect(dynamic.disabled).toBe(true); // not available until the mission profile is on
    expect(screen.getByText("EXPERIMENTAL")).toBeTruthy();
  });
  it("lets a person choose static only, dynamic only or both", async () => {
    const send = vi.spyOn(backend, "interaction").mockResolvedValue(interaction());
    render(<GestureControlPanel />);
    await act(async () => { await Promise.resolve(); });
    fireEvent.change(screen.getByLabelText("Gestures used"), { target: { value: "dynamic" } });
    expect(send).toHaveBeenLastCalledWith({ sources: "dynamic" });
  });
});
