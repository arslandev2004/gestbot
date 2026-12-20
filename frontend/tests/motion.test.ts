// @vitest-environment node
import { describe, expect, it } from "vitest";
import { BEND_MS, legHeight, RobotMotion, SHIN, SOLE, THIGH } from "../src/components/robot/three/motion";
import { initialRobot } from "../src/lib/stores/stores";
import type { MissionStatus, RobotStatus } from "../src/types/api";

const timing = { moveMs: 750, rotateMs: 650, reduce: false };
const mission = (pkg: MissionStatus["package"]) => ({ package: pkg }) as MissionStatus;
const robot = (change: Partial<RobotStatus> = {}): RobotStatus => ({ ...initialRobot, ...change });

/* Runs the clock in 16 ms steps and returns every frame. */
function play(motion: RobotMotion, clock: { t: number }, ms: number) {
  const frames = [];
  for (let spent = 0; spent < ms; spent += 16) {
    clock.t += 16;
    frames.push(structuredClone(motion.frame(clock.t)));
  }
  return frames;
}
function rig(start = robot()) {
  const motion = new RobotMotion(start), clock = { t: 0 };
  motion.frame(0);
  return { motion, clock };
}

describe("humanoid motion", () => {
  it("walks to the new cell with alternating legs, a foot on the ground, and never slides", () => {
    const { motion, clock } = rig();
    motion.set(robot({ position: { x: 1, y: 0 }, state: "moving", action: "forward" }), timing);
    const frames = play(motion, clock, 750);
    const walking = frames.filter((f) => f.anim === "walking");
    expect(walking.length).toBeGreaterThan(40);
    expect(Math.max(...walking.map((f) => f.joints.legL - f.joints.legR))).toBeGreaterThan(0.5);
    expect(Math.min(...walking.map((f) => f.joints.legL - f.joints.legR))).toBeLessThan(-0.5);
    for (const f of walking) {
      const lowest = f.hipY - Math.max(legHeight(f.joints.legL, f.joints.kneeL), legHeight(f.joints.legR, f.joints.kneeR));
      expect(lowest).toBeCloseTo(SOLE, 5);
    }
    expect(frames.at(-1)?.x).toBe(1);
  });

  it("turns the short way, stepping, without leaving its cell", () => {
    const { motion, clock } = rig(robot({ heading: "up" }));
    motion.set(robot({ heading: "right", state: "rotating", action: "rotate" }), timing);
    const frames = play(motion, clock, 700);
    expect(frames.some((f) => f.anim === "turning")).toBe(true);
    expect(frames.every((f) => f.x === 0 && f.y === 0)).toBe(true);
    expect(Math.sin(frames.at(-1)?.yaw ?? 0)).toBeCloseTo(1, 5); // facing right
    expect(Math.max(...frames.map((f, i) => Math.abs(f.yaw - (frames[i - 1]?.yaw ?? f.yaw))))).toBeLessThan(0.2);
  });

  it("freezes on a pause and goes on afterwards", () => {
    const { motion, clock } = rig();
    const moving = robot({ position: { x: 1, y: 0 }, state: "moving", action: "forward" });
    motion.set(moving, timing);
    play(motion, clock, 300);
    motion.set({ ...moving, state: "paused" }, timing);
    const held = play(motion, clock, 500);
    expect(held.at(-1)?.x).toBeCloseTo(held[0]?.x ?? -1, 5);
    motion.set(moving, timing);
    expect(play(motion, clock, 600).at(-1)?.x).toBe(1);
  });

  it("after a stop, walks back to where the backend says it is and then stands stopped", () => {
    const start = robot({ mission: mission("at_pickup") });
    const { motion, clock } = rig(start);
    motion.set({ ...start, position: { x: 1, y: 0 }, state: "moving", action: "forward" }, timing);
    play(motion, clock, 300);
    motion.set({ ...start, state: "stopped", latched: true }, timing);
    const last = play(motion, clock, 600).at(-1);
    expect(last).toMatchObject({ x: 0, anim: "stopped" });
  });

  it("bends to collect, carries the box in both hands, and bends again to set it down", () => {
    const { motion, clock } = rig(robot({ mission: mission("at_pickup") }));
    motion.set(robot({ state: "active", action: "pickup", mission: mission("on_robot") }), timing);
    const lifting = play(motion, clock, BEND_MS + 300);
    expect(Math.max(...lifting.map((f) => f.joints.bend))).toBeGreaterThan(0.6);
    expect(lifting[0]?.grip).toBe(0);
    expect(lifting.at(-1)).toMatchObject({ grip: 1, rest: "pad" });
    expect(lifting.at(-1)?.joints.elbowL).toBeCloseTo(1.15, 1);
    motion.set(robot({ state: "active", action: "deliver", mission: mission("delivered") }), timing);
    const placing = play(motion, clock, BEND_MS + 300);
    expect(placing.some((f) => f.anim === "bending")).toBe(true);
    expect(placing.at(-1)).toMatchObject({ grip: 0, rest: "house" });
    motion.set(robot({ mission: mission("at_pickup") }), timing); // reset
    expect(play(motion, clock, 100).at(-1)).toMatchObject({ grip: 0, rest: "pad" });
  });

  it("jumps straight there with reduced motion, and on a reset", () => {
    const { motion, clock } = rig();
    motion.set(robot({ position: { x: 2, y: 0 }, state: "moving", action: "forward" }), { ...timing, reduce: true });
    expect(play(motion, clock, 32).at(-1)?.x).toBe(2);
    motion.set(robot(), timing); // a reset is not walked
    expect(play(motion, clock, 32).at(-1)?.x).toBe(0);
    expect(THIGH + SHIN).toBeGreaterThan(0.8);
  });
});
