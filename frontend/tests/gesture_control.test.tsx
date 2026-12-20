import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { backend } from "../src/lib/backend/client";
import { GestureControlPanel, derivePhase, guideFor, interactionStore } from "../src/features/studio/GestureControl";
import { decisionStore, dynamicStore, initialRobot, linkStore, robotStore } from "../src/lib/stores/stores";
import type { DynamicRecognition, Interaction, LastAction, MissionStatus } from "../src/types/api";

const interaction = (c: Partial<Interaction> = {}): Interaction => ({ mode: "mission", sources: "hybrid", dynamic: false, swap_directions: false,
  direction_space: "raw_camera_image", executed: 0, static_overrides: { fist: "pickup", ok: "deliver" }, dynamic_map: {}, dynamic_status: "experimental",
  threshold: 0.65, last: null, ...c });
const mission = (c: Partial<MissionStatus> = {}) => ({ state: "navigate_to_pickup", package: "at_pickup", objective: "", commands: 0, blocked: 0, started_at: null,
  finished_at: null, elapsed_s: null, can_pickup: false, can_deliver: false, pickup: { x: -2, y: 2 }, delivery: { x: 2, y: -2 }, pickup_radius: 1, grid: 2, obstacles: [], last_event: null, ...c }) as MissionStatus;
const keys = (g: ReturnType<typeof guideFor>) => g.items.map((i) => i.key);
const act1 = (c: Partial<LastAction>): LastAction => ({ command: "forward", source: "gesture", gesture: "one", accepted: true, message: "Moving one step right", at: new Date().toISOString(), ...c });

afterEach(() => { vi.restoreAllMocks(); interactionStore.set(null); robotStore.set(initialRobot); dynamicStore.set(null); decisionStore.set(null); linkStore.reset(); });

describe("the mission guide follows the mission stage", () => {
  it("shows directions while navigating, the Fist at the package and OK at the destination", () => {
    expect(keys(guideFor(mission(), interaction()))).toEqual(["forward", "backward", "left", "right"]);
    const pick = guideFor(mission({ can_pickup: true }), interaction());
    expect(pick.title).toBe("Ready to collect");
    expect(pick.items[0]).toMatchObject({ key: "pickup", hand: "fist", highlight: true });
    expect(guideFor(mission({ package: "on_robot", state: "transporting" }), interaction()).title).toContain("Transporting");
    const drop = guideFor(mission({ package: "on_robot", can_deliver: true }), interaction());
    expect(drop.items[0]).toMatchObject({ key: "deliver", hand: "ok" });
    expect(guideFor(mission({ state: "delivery_completed", package: "delivered" }), interaction()).items).toEqual([]);
  });
  it("adds the experimental swipes only when dynamic commands are on, and explains standard mode", () => {
    expect(keys(guideFor(mission(), interaction({ dynamic: true })))).toContain("d-fwd");
    expect(keys(guideFor(mission(), interaction()))).not.toContain("d-fwd");
    expect(guideFor(mission({ can_pickup: true }), interaction({ mode: "standard" })).note).toContain("Delivery mission gestures");
  });
  it("always shows STOP", () => {
    set(mission({ can_deliver: true, package: "on_robot" }), interaction({ dynamic: true }));
    render(<GestureControlPanel />);
    expect(screen.getByTestId("guide-stop").textContent).toContain("STOP");
    expect(screen.getByTestId("guide-deliver").dataset.highlight).toBe("true");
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
  const base = { latched: false, action: null, last: null, decision: null, now: Date.now() };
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
    const mode = screen.getByRole("checkbox", { name: /Delivery mission gestures/ });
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
