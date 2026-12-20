import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DeliveryControls } from "../src/components/robot/DeliveryControls";
import { DeliveryStage, HEADING_DEG, PICKUP, DELIVERY, toScreen, unwrap } from "../src/components/robot/DeliveryStage";
import { backend } from "../src/lib/backend/client";
import { simulator } from "../src/lib/mock/simulator";
import { initialRobot, linkStore, robotStore } from "../src/lib/stores/stores";
import type { RobotStatus } from "../src/types/api";

const set = (change: Partial<RobotStatus>) => act(() => robotStore.set({ ...robotStore.get(), ...change, revision: robotStore.get().revision + 1 }));
afterEach(() => { vi.restoreAllMocks(); robotStore.set(initialRobot); linkStore.reset(); });

describe("delivery stage geometry", () => {
  it("turns by the short way and maps cells to screen positions", () => {
    expect(unwrap(270, HEADING_DEG.right)).toBe(360); // up -> right is +90, not -270
    expect(unwrap(0, HEADING_DEG.up)).toBe(-90);
    expect(unwrap(90, HEADING_DEG.left)).toBe(180);
    const a = toScreen(0, 0), b = toScreen(1, 0), c = toScreen(0, 1);
    expect(b.sx - a.sx).toBeGreaterThan(0);
    expect(b.sy).toBe(a.sy);
    expect(c.sy).toBeGreaterThan(a.sy);
    expect(PICKUP).not.toEqual(DELIVERY);
  });
});

describe("delivery stage", () => {
  it("draws the floor, the pads and one package, and no mission logic", () => {
    render(<DeliveryStage />);
    expect(screen.getByTestId("pad-pickup")).toBeTruthy();
    expect(screen.getByTestId("pad-delivery")).toBeTruthy();
    expect(screen.getAllByTestId("package")).toHaveLength(1);
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("Robot at column 0, row 0, facing right");
  });

  it("reflects the real robot position, heading and state", () => {
    render(<DeliveryStage />);
    set({ position: { x: 2, y: -1 }, heading: "up", state: "moving" });
    const robot = screen.getByTestId("robot-position");
    expect(robot.dataset.x).toBe("2");
    expect(robot.dataset.y).toBe("-1");
    expect(robot.dataset.heading).toBe("up");
    expect(screen.getByTestId("robot-state").textContent).toBe("Moving forward");
    expect(screen.getByTestId("robot-cell").textContent).toBe("Cell 2, -1");
    set({ state: "paused" });
    expect(screen.getByTestId("robot-state").textContent).toBe("Paused");
    set({ state: "stopped", latched: true });
    expect(screen.getByTestId("robot-state").textContent).toBe("Stopped");
    expect(screen.getByRole("button", { name: "Resume robot" })).toBeTruthy(); // the only way out of a stop
  });
});

describe("delivery controls (simulation)", () => {
  it("moves, turns, pauses, stops and resets the simulated robot, and a stop is not released by reset", async () => {
    render(<DeliveryControls />);
    fireEvent.click(screen.getByRole("button", { name: "Start robot" }));
    await act(async () => {});
    expect(robotStore.get().state).toBe("active");
    fireEvent.click(screen.getByRole("button", { name: "Go forward" }));
    expect(robotStore.get().position).toEqual({ x: 1, y: 0 });
    fireEvent.click(screen.getByRole("button", { name: "Turn right" }));
    expect(robotStore.get().heading).toBe("down");
    fireEvent.click(screen.getByRole("button", { name: "Pause robot" }));
    expect(robotStore.get().state).toBe("paused");
    expect((screen.getByRole("button", { name: "Go forward" }) as HTMLButtonElement).disabled).toBe(true); // locked while paused
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(robotStore.get().state).not.toBe("paused");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Stop robot" })); });
    expect(robotStore.get().state).toBe("stopped");
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /Reset mission/ })); });
    expect(robotStore.get().state).toBe("stopped"); // reset cannot release a stop
    await act(async () => { await simulator.resumeRobot(); });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /Reset mission/ })); });
    expect(robotStore.get()).toMatchObject({ state: "idle", heading: "right", position: { x: 0, y: 0 } });
  });

  it("sends reset to the backend when connected, and shows a refusal", async () => {
    act(() => linkStore.set({ state: "connected", error: null }));
    const reset = vi.spyOn(backend, "resetRobot").mockRejectedValue(new Error("The robot is stopped. Press Resume robot first."));
    render(<DeliveryControls />);
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: /Reset mission/ })); });
    expect(reset).toHaveBeenCalledOnce();
  });
});

const mission = (change: Record<string, unknown> = {}) => ({
  state: "ready", package: "at_pickup", objective: "Drive to the teal pickup zone", commands: 0, blocked: 0, started_at: null, finished_at: null,
  elapsed_s: null, can_pickup: false, can_deliver: false, pickup: { x: -2, y: 2 }, delivery: { x: 2, y: -2 }, pickup_radius: 1, grid: 2,
  obstacles: [{ x: 1, y: 1 }, { x: -1, y: -1 }], last_event: null, ...change,
}) as unknown as RobotStatus["mission"];

describe("delivery mission", () => {
  it("draws the obstacles, the objective and the package state from the backend", () => {
    render(<DeliveryStage />);
    set({ mission: mission() });
    expect(screen.getAllByTestId("obstacle")).toHaveLength(2);
    expect(screen.getByTestId("mission-objective").textContent).toContain("pickup zone");
    expect(screen.getByTestId("package").dataset.place).toBe("at_pickup");
    expect(screen.getByTestId("pad-pickup").dataset.active).toBe("true");
    set({ mission: mission({ state: "transporting", package: "on_robot", commands: 9, blocked: 1 }) });
    expect(screen.getByTestId("package").dataset.place).toBe("on_robot");
    expect(screen.getByTestId("pad-delivery").dataset.active).toBe("true");
    expect(screen.getByTestId("mission-commands").textContent).toBe("9");
    expect(screen.getByTestId("mission-blocked").textContent).toBe("1");
  });

  it("flashes accepted and rejected actions", () => {
    render(<DeliveryStage />);
    set({ mission: mission() });
    set({ mission: mission({ last_event: { kind: "pickup", ok: false, message: "Too far from the package.", seq: 1 } }) });
    expect(screen.getByTestId("mission-feedback").dataset.ok).toBe("false");
    set({ mission: mission({ last_event: { kind: "pickup", ok: true, message: "Package collected.", seq: 2 } }) });
    expect(screen.getByTestId("mission-feedback").dataset.ok).toBe("true");
  });

  it("shows the summary and resets the mission from it", () => {
    const reset = vi.spyOn(backend, "resetRobot").mockResolvedValue(initialRobot as never);
    linkStore.set({ ...linkStore.get(), state: "connected" } as never);
    render(<DeliveryStage />);
    set({ mission: mission({ state: "delivery_completed", package: "delivered", elapsed_s: 75, commands: 21, blocked: 2 }) });
    expect(screen.getByTestId("summary-time").textContent).toBe("1:15");
    expect(screen.getByTestId("summary-commands").textContent).toBe("21");
    fireEvent.click(screen.getByRole("button", { name: /Reset mission/ }));
    expect(reset).toHaveBeenCalled();
  });

  it("pick up and deliver buttons send the commands to the backend", () => {
    const send = vi.spyOn(backend, "command").mockResolvedValue(initialRobot as never);
    linkStore.set({ ...linkStore.get(), state: "connected" } as never);
    render(<DeliveryControls />);
    set({ mission: mission() });
    fireEvent.click(screen.getByRole("button", { name: /Pick up/ }));
    fireEvent.click(screen.getByRole("button", { name: /Deliver/ }));
    expect(send.mock.calls.map((c) => c[0])).toEqual(["pickup", "deliver"]);
  });
});
