/* eslint-disable @typescript-eslint/no-non-null-assertion -- the registry entries under test exist */
import { readFileSync } from "node:fs";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { handOrientation, poseArm, sideFor, wristTarget } from "../src/components/robot/three/armPose";
import { buildHumanoid } from "../src/components/robot/three/humanoid";
import { BLEND_MS, hold, PAUSE_MS, Player, pose, REST, sample, SHAPES, type HandPose } from "../src/features/imitation/pose";
import { findEntry, REGISTRY } from "../src/features/imitation/registry";

const json = (path: string) => JSON.parse(readFileSync(`../configs/${path}`, "utf8")) as Record<string, unknown>;
const run = (player: Player, ms: number) => { for (let t = 0; t < ms; t += 16) player.step(16); return player.current; };
const wrist = (p: HandPose) => [p.x, p.y, p.z, p.roll, p.pitch, p.turn, ...p.curl];

describe("gesture animation registry", () => {
  it("covers every model class once under its own identifier", () => {
    const classes = json("live_recognition.json").classes as string[];
    const dynamic = (json("dynamic_gesture_catalogue.json").gestures as { label: string }[]).map((g) => g.label);
    const ids = REGISTRY.map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(REGISTRY.filter((e) => e.source === "static").map((e) => e.id)).toEqual(classes);
    expect(REGISTRY.filter((e) => e.source === "dynamic").map((e) => e.id)).toEqual(dynamic);
    expect(dynamic).toHaveLength(27);
  });

  it("marks what it cannot show, and keeps every value in range", () => {
    expect(REGISTRY.filter((e) => e.fidelity === "missing").map((e) => e.id))
      .toEqual(["class_20", "class_21"]);
    for (const e of REGISTRY) {
      expect(e.animation === null).toBe(e.fidelity === "missing");
      const keys = e.animation?.keys ?? [];
      keys.forEach((k, i) => {
        expect(k.at).toBeGreaterThanOrEqual(keys[i - 1]?.at ?? 0);
        expect(k.at).toBeLessThanOrEqual(1);
        for (const v of [...k.pose.curl, k.pose.spread, k.pose.thumbOut, k.pose.thumbCurl]) expect(v >= 0 && v <= 1).toBe(true);
      });
      if (keys.length > 1) expect(keys[keys.length - 1]!.at).toBe(1);
    }
  });
});

describe("gesture playback", () => {
  const lift = findEntry("class_03")!.animation!;

  it("samples keyframes over the gesture's own duration", () => {
    expect(sample(lift, 0).y).toBeCloseTo(-0.16);
    expect(sample(lift, 450).y).toBeCloseTo(-0.01);
    expect(sample(lift, 5000).y).toBeCloseTo(0.14);
  });

  it("blends from the pose on screen, also when interrupted, and resets to rest", () => {
    const player = new Player();
    player.play(hold(pose(SHAPES.fist)));
    player.step(BLEND_MS / 2);
    const halfway = player.current;
    expect(halfway.curl[0]).toBeGreaterThan(REST.curl[0]);
    expect(halfway.curl[0]).toBeLessThan(1);
    player.play(hold(pose(SHAPES.open))); // interrupt
    player.step(1);
    expect(player.current.curl[0]).toBeCloseTo(halfway.curl[0], 2);
    expect(run(player, 500).curl[0]).toBe(0);
    player.reset();
    expect(wrist(run(player, 500))).toEqual(wrist(REST));
    expect(player.phase).toBe("rest");
  });

  it("repeats a moving gesture without a jump", () => {
    const player = new Player();
    player.play(lift);
    let last = run(player, BLEND_MS), biggest = 0;
    for (let t = 0; t < 2 * (lift.ms + PAUSE_MS); t += 16) {
      const next = player.step(16);
      biggest = Math.max(biggest, Math.abs(next.y - last.y));
      last = next;
    }
    expect(biggest).toBeLessThan(0.03);
  });

  it("holds still on a freeze and returns to rest afterwards", () => {
    const player = new Player();
    player.play(lift);
    run(player, 600);
    player.freeze(true);
    const held = player.current;
    player.play(hold(pose(SHAPES.fist)));
    expect(run(player, 2000)).toBe(held);
    player.freeze(false);
    expect(wrist(run(player, 600))).toEqual(wrist(REST));
  });
});

describe("articulated humanoid", () => {
  const robot = buildHumanoid({ articulated: true });
  const tips = (p: HandPose) => {
    const hand = robot.arms.right.fingers!;
    hand.apply(p);
    robot.root.updateMatrixWorld(true);
    return hand.tips.map((tip) => hand.root.worldToLocal(tip.getWorldPosition(new THREE.Vector3())));
  };

  it("moves each finger on its own", () => {
    const open = tips(pose(SHAPES.open)), one = tips(pose(SHAPES.one));
    expect(one[0]!.y).toBeGreaterThan(0.18); // index stays up
    for (const i of [1, 2, 3]) expect(one[i]!.y).toBeLessThan(open[i]!.y - 0.06);
    const ok = tips(pose(SHAPES.ok));
    expect(ok[4]!.distanceTo(ok[0]!)).toBeLessThan(0.05); // thumb meets index
  });

  it("puts the wrist where the pose says, turned the way it says, on either arm", () => {
    for (const mirror of [true, false]) {
      const side = sideFor(mirror), arm = side === 1 ? robot.arms.left : robot.arms.right;
      const p = pose(SHAPES.thumb, { roll: -90, x: 0.1, y: 0.1 });
      poseArm(arm, side, p);
      robot.root.updateMatrixWorld(true);
      const at = arm.shoulder.parent!.worldToLocal(arm.hand.getWorldPosition(new THREE.Vector3()));
      expect(at.distanceTo(wristTarget(p, side))).toBeLessThan(0.02);
      expect(arm.hand.getWorldQuaternion(new THREE.Quaternion()).angleTo(handOrientation(p, side))).toBeLessThan(1e-3);
      const thumb = arm.fingers!.tips[4]!.getWorldPosition(new THREE.Vector3());
      expect(thumb.y).toBeGreaterThan(arm.hand.getWorldPosition(new THREE.Vector3()).y); // thumbs up stays up
    }
  });

  it("leaves the delivery courier's simple hands alone", () => {
    expect(buildHumanoid().arms.left.fingers).toBeNull();
  });
});
