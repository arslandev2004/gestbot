import { describe, expect, it, vi } from "vitest";
import { simulateTrial } from "../src/features/lab/trials";
import { Simulator } from "../src/lib/mock/simulator";
import { createEventApplier } from "../src/lib/realtime/applyEvent";
import {
  commandStore, initialRobot, interpretationStore, manualOverrideStore, predictionHistoryStore,
  robotStore, sessionStore,
} from "../src/lib/stores/stores";
import type { RobotState, ServerEvent } from "../src/types/api";

const hand = (label: string, score = 0.95) => ({ label, score, handedness: "Right" as const });
const started = () => {
  const simulator = new Simulator();
  simulator.startSession();
  return simulator;
};

describe("simulated gestures", () => {
  it.each([["one", "moving"], ["two_up", "rotating"], ["palm", "greeting"], ["like", "happy"],
    ["dislike", "disappointed"], ["peace", "celebrating"], ["rock", "dancing"], ["call", "attention"],
    ["three2", "active"]])(
    "%s makes the robot %s, then it ends and goes idle", (label, state) => {
      vi.useFakeTimers();
      started().showHands([hand(label)]);
      expect(robotStore.get().state).toBe(state);
      vi.advanceTimersByTime(2600);
      expect(robotStore.get()).toMatchObject({ state: "active", action: null });
      vi.advanceTimersByTime(5000);
      expect(robotStore.get().state).toBe("idle");
    });

  it("moves one step, rotates, and stays inside the area", () => {
    const simulator = started();
    for (let i = 0; i < 3; i++) simulator.showHands([hand("one")]);
    expect(robotStore.get().position).toEqual({ x: 2, y: 0 });
    expect(robotStore.get().last_action?.message).toContain("edge");
    simulator.showHands([hand("two_up")]);
    simulator.showHands([hand("one")]);
    expect(robotStore.get()).toMatchObject({ heading: "down", position: { x: 2, y: 1 } });
  });

  it("steps backward without turning, and rotates left", () => {
    const simulator = started();
    simulator.showHands([hand("peace_inverted")]);
    expect(robotStore.get()).toMatchObject({ heading: "right", position: { x: -1, y: 0 } });
    simulator.showHands([hand("two_up_inverted")]);
    expect(robotStore.get().heading).toBe("up");
  });

  it("changes speed within limits and toggles mute", () => {
    const simulator = started();
    for (let i = 0; i < 3; i++) simulator.showHands([hand("four")]);
    expect(robotStore.get().speed).toBe(3);
    for (let i = 0; i < 4; i++) simulator.showHands([hand("three")]);
    expect(robotStore.get().speed).toBe(1);
    simulator.showHands([hand("mute")]);
    expect(robotStore.get().muted).toBe(true);
  });

  it("pauses with a fist and continues with ok", () => {
    const simulator = started();
    simulator.showHands([hand("rock")]);
    simulator.showHands([hand("fist")]);
    simulator.showHands([hand("like")]);
    expect(robotStore.get().state).toBe("paused");
    simulator.showHands([hand("ok")]);
    expect(robotStore.get().state).toBe("dancing");
  });

  it("returns to the centre", () => {
    const simulator = started();
    simulator.showHands([hand("one")]);
    simulator.showHands([hand("stop_inverted")]);
    expect(robotStore.get().position).toEqual({ x: 0, y: 0 });
  });
});

describe("simulated safety behaviour", () => {
  it.each(["stop"])("%s stops and latches", (label) => {
    const simulator = started();
    simulator.showHands([hand("one")]);
    simulator.showHands([hand(label)]);
    expect(robotStore.get()).toMatchObject({ state: "stopped", latched: true, action: null });
  });

  it("does not stop for a rejected stop, and does nothing for unmapped gestures", () => {
    const simulator = started();
    for (const label of ["no_gesture"]) simulator.showHands([hand(label)]);
    simulator.showHands([hand("stop", 0.62)]);
    expect(robotStore.get()).toMatchObject({ state: "idle", last_action: null });
  });

  it("keeps a button stop until resume, whatever gesture is shown", async () => {
    const simulator = started();
    await simulator.stopRobot();
    for (const label of ["ok", "one", "like", "four", "three"]) simulator.showHands([hand(label)]);
    expect(robotStore.get().state).toBe("stopped");
    expect(interpretationStore.get()).toContain("stopped");
    await simulator.resumeRobot();
    expect(robotStore.get()).toMatchObject({ state: "idle", latched: false });
  });

  it("releases a gesture stop with the next command gesture", () => {
    const simulator = started();
    simulator.showHands([hand("stop")]);
    expect(robotStore.get().state).toBe("stopped");
    simulator.showHands([hand("like")]);
    expect(robotStore.get()).toMatchObject({ state: "happy", latched: false });
  });

  it("repeated stop changes nothing", async () => {
    const simulator = new Simulator();
    expect((await simulator.stopRobot()).changed).toBe(true);
    expect((await simulator.stopRobot()).changed).toBe(false);
    expect(commandStore.get()).toHaveLength(1);
  });

  it("resume with nothing to resume changes nothing", async () => {
    expect((await new Simulator().resumeRobot()).changed).toBe(false);
    expect(robotStore.get().state).toBe("idle");
  });

  it("stop wins over another hand; different commands conflict", () => {
    const simulator = started();
    simulator.showHands([hand("one"), hand("peace")]);
    expect(interpretationStore.get()).toContain("different");
    expect(robotStore.get().state).toBe("idle");
    simulator.showHands([hand("one"), hand("stop")]);
    expect(robotStore.get().state).toBe("stopped");
  });

  it("manual override ignores commands but not the safety stop", () => {
    const simulator = started();
    manualOverrideStore.set(true);
    simulator.showHands([hand("one")]);
    expect(robotStore.get().state).toBe("idle");
    simulator.showHands([hand("stop")]);
    expect(robotStore.get().state).toBe("stopped");
  });

  it("ignores input unless the session is running, and ending it never leaves the robot moving", () => {
    const simulator = new Simulator();
    simulator.showHands([hand("one")]);
    expect(robotStore.get().state).toBe("idle");
    simulator.startSession();
    simulator.showHands([hand("one")]);
    simulator.stopSession();
    expect(sessionStore.get()).toBe("off");
    expect(robotStore.get().state).toBe("paused");
  });

  it("keeps history bounded", () => {
    const simulator = started();
    for (let i = 0; i < 80; i++) simulator.showHands([hand("like")]);
    expect(predictionHistoryStore.get()).toHaveLength(50);
  });
});

describe("server events", () => {
  const event = (sequence: number, state: RobotState, schema_version = 1): ServerEvent => ({
    event_id: "e", type: "robot.state", timestamp: "2026-12-10T00:00:00Z", schema_version, sequence,
    payload: { ...initialRobot, state, latched: state === "stopped", revision: sequence },
  });

  it("ignores old, repeated and unknown-version messages", () => {
    const apply = createEventApplier();
    apply(event(5, "stopped"));
    apply(event(4, "idle"));
    apply(event(5, "idle"));
    apply(event(9, "idle", 2));
    expect(robotStore.get().state).toBe("stopped");
  });
});

describe("testing lab simulation", () => {
  it("covers all four outcomes", () => {
    expect(simulateTrial("three", "correct", 1).outcome).toBe("correct");
    expect(simulateTrial("three", "confused", 2)).toMatchObject({ predicted: "four", outcome: "incorrect" });
    expect(simulateTrial("three", "low", 3).outcome).toBe("rejected");
    expect(simulateTrial("three", "missed", 4)).toMatchObject({ predicted: null, outcome: "missed" });
  });
});
