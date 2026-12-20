// @vitest-environment node
/* The Package Delivery guide data must agree with the backend's configuration and with the model's labels. */
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { handPoints } from "../src/components/hand/handShape";
import { DELIVERY_ACTIONS, DELIVERY_MAPPING, availability, nextAction } from "../src/lib/delivery";
import { COMMAND_NAMES, GESTURES } from "../src/lib/gestures";
import { initialRobot } from "../src/lib/stores/stores";
import type { MissionStatus, RobotStatus } from "../src/types/api";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const config = JSON.parse(read("../../configs/delivery_gestures.json")) as { mapping: Record<string, string>; default_mode: string };
const robot = (r: Partial<RobotStatus> = {}, m: Partial<MissionStatus> | null = {}): RobotStatus => ({
  ...initialRobot, ...r,
  mission: m === null ? undefined : ({ package: "at_pickup", state: "navigate_to_pickup", can_pickup: false, can_deliver: false, can_return: true,
    returning: false, destination: 3, ...m } as MissionStatus),
});
const action = (id: string) => {
  const found = DELIVERY_ACTIONS.find((a) => a.id === id);
  if (!found) throw new Error(`no delivery action ${id}`);
  return found;
};

describe("contract with configs/delivery_gestures.json", () => {
  it("draws exactly the gestures the backend maps, to the same commands", () => {
    expect(DELIVERY_MAPPING).toEqual(config.mapping);
    expect(config.default_mode).toBe("mission");
  });
  it("only uses real model labels, and every command has a name", () => {
    const labels = new Set(GESTURES.map((g) => g.label));
    for (const a of DELIVERY_ACTIONS) {
      expect(a.gestures.every((g) => labels.has(g))).toBe(true);
      expect(a.gestures.every((g) => handPoints(g).length === 21)).toBe(true);
      if (a.command !== ("stop" as string)) expect(COMMAND_NAMES[a.command]).toBeTruthy();
    }
    expect(DELIVERY_ACTIONS.map((a) => a.command).sort()).toEqual(
      ["backward", "deliver", "forward", "pickup", "return_depot", "rotate", "rotate_180", "rotate_left", "stop"].sort());
  });
});

describe("when each action can work", () => {
  it("always allows STOP and blocks everything else while stopped or paused", () => {
    expect(availability(action("stop"), robot({ latched: true, state: "stopped" })).ok).toBe(true);
    for (const a of DELIVERY_ACTIONS.filter((x) => x.id !== "stop")) {
      expect(availability(a, robot({ latched: true, state: "stopped" })).ok).toBe(false);
      expect(availability(a, robot({ state: "paused" })).reason).toContain("Continue");
    }
  });
  it("needs the backend for the mission actions in the simulation", () => {
    for (const id of ["pickup", "deliver", "depot"]) expect(availability(action(id), robot({}, null)).reason).toContain("backend");
    expect(availability(action("forward"), robot({}, null)).ok).toBe(true);
  });
  it("follows the mission rules", () => {
    expect(availability(action("pickup"), robot()).ok).toBe(false);
    expect(availability(action("pickup"), robot({}, { can_pickup: true })).ok).toBe(true);
    expect(availability(action("pickup"), robot({}, { package: "on_robot", can_pickup: true })).reason).toContain("tray");
    expect(availability(action("deliver"), robot()).reason).toContain("Pick up");
    expect(availability(action("deliver"), robot({}, { package: "on_robot", destination: 4 })).reason).toContain("house 4");
    expect(availability(action("deliver"), robot({}, { package: "on_robot", can_deliver: true })).ok).toBe(true);
    expect(availability(action("depot"), robot({}, { package: "on_robot" })).reason).toContain("Deliver");
    expect(availability(action("depot"), robot({}, { can_return: false })).reason).toContain("depot");
    expect(availability(action("depot"), robot({}, { returning: true })).ok).toBe(false);
    expect(availability(action("depot"), robot()).ok).toBe(true);
  });
  it("points at the next action", () => {
    expect(nextAction(robot())).toBeNull();
    expect(nextAction(robot({}, { can_pickup: true }))).toBe("pickup");
    expect(nextAction(robot({}, { package: "on_robot", can_deliver: true }))).toBe("deliver");
    expect(nextAction(robot({}, { package: "delivered", state: "delivery_completed" }))).toBe("depot");
    expect(nextAction(robot({ latched: true }, { can_pickup: true }))).toBeNull();
  });
});
