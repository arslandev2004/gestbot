/* Turns the robot's authoritative status into a position, a heading and joint angles, frame by frame.
   Pure: no Three.js and no DOM, so it can be tested. The status says where the robot is; this only decides how
   it gets there on screen. */
import type { Heading, RobotStatus } from "../../../types/api";

export const THIGH = 0.45, SHIN = 0.45, SOLE = 0.08;
export const BEND_MS = 900; // as long as the backend's pick-up and deliver actions
export const SETTLE_MS = 350; // a STOP moves the robot back to where the backend says it is
const DEGREES: Record<Heading, number> = { right: 0, down: 90, left: 180, up: 270 };

/* Positive is forwards (swing, bend, nod) or folded (knee, elbow). */
export interface Joints {
  bend: number; nod: number; turnHead: number; sway: number; lift: number;
  legL: number; legR: number; kneeL: number; kneeR: number;
  armL: number; armR: number; elbowL: number; elbowR: number; outL: number; outR: number;
}

const REST: Joints = { bend: 0, nod: 0, turnHead: 0, sway: 0, lift: 0, legL: 0, legR: 0, kneeL: 0, kneeR: 0,
  armL: 0, armR: 0, elbowL: 0.15, elbowR: 0.15, outL: 0.1, outR: 0.1 };

export type Anim = "idle" | "walking" | "turning" | "bending" | "stopped" | "paused" | "expressing";

export interface Frame {
  x: number; y: number; // cells
  yaw: number; // radians; 0 faces the camera (down the map)
  hipY: number; // hip height that keeps the lower foot on the ground
  joints: Joints;
  anim: Anim;
  grip: number; // 1 = the package is in the hands
  rest: "pad" | "house"; // where the package is when it is not in the hands
}

export interface Timing { moveMs: number; rotateMs: number; reduce: boolean }

export function legHeight(leg: number, knee: number): number {
  return THIGH * Math.cos(leg) + SHIN * Math.cos(leg - knee);
}

interface Tween { from: number; to: number; start: number; ms: number }
const at = (w: Tween, t: number) => (w.ms <= 0 ? w.to : w.from + (w.to - w.from) * Math.min(1, Math.max(0, (t - w.start) / w.ms)));
const still = (value: number): Tween => ({ from: value, to: value, start: 0, ms: 0 });
const nearest = (from: number, to: number) => from + ((((to - from) % 360) + 540) % 360) - 180;

export class RobotMotion {
  private t = 0;
  private last: number | null = null;
  private frozen = false;
  private status: RobotStatus;
  private px: Tween;
  private py: Tween;
  private turn: Tween;
  private phase = 0; // walk cycle: one turn of the circle per cell, two steps
  private x: number;
  private y: number;
  private joints: Joints = { ...REST };
  private pkg: string;
  private handover: { start: number; to: number } | null = null;

  constructor(status: RobotStatus) {
    this.status = status;
    this.x = status.position.x;
    this.y = status.position.y;
    this.px = still(this.x);
    this.py = still(this.y);
    this.turn = still(DEGREES[status.heading]);
    this.pkg = status.mission?.package ?? "at_pickup";
  }

  set(status: RobotStatus, timing: Timing): void {
    this.status = status;
    const halted = status.state === "stopped" || status.state === "disconnected";
    /* A pause freezes the picture. A stop does too without a mission; with one, the backend has moved the robot
       back to where it truly is, and it steps back there. */
    this.frozen = status.state === "paused" || (halted && !status.mission);
    const ms = (normal: number) => (timing.reduce ? 0 : halted ? SETTLE_MS : normal);
    const { x, y } = status.position;
    if (x !== this.px.to || y !== this.py.to) {
      const far = status.action === null && !halted && status.state !== "moving"; // a reset: no walk across the map
      const duration = far ? 0 : ms(timing.moveMs);
      this.px = { from: this.x, to: x, start: this.t, ms: duration };
      this.py = { from: this.y, to: y, start: this.t, ms: duration };
    }
    const heading = nearest(this.turn.to, DEGREES[status.heading]);
    if (heading !== this.turn.to) {
      const quarters = Math.max(1, Math.round(Math.abs(heading - this.turn.to) / 90)); // a half turn takes twice as long
      this.turn = { from: at(this.turn, this.t), to: heading, start: this.t, ms: ms(timing.rotateMs * quarters) };
    }
    const pkg = status.mission?.package ?? "at_pickup";
    if (pkg !== this.pkg) {
      const moved = (this.pkg === "at_pickup" && pkg === "on_robot") || (this.pkg === "on_robot" && pkg === "delivered");
      this.handover = moved && !timing.reduce ? { start: this.t, to: pkg === "on_robot" ? 1 : 0 } : null;
      this.pkg = pkg;
    }
  }

  frame(now: number, reduce = false): Frame {
    const dt = this.last === null ? 0 : Math.min(250, Math.max(0, now - this.last));
    this.last = now;
    if (!this.frozen) this.t += dt;
    const t = this.t;

    const x = at(this.px, t), y = at(this.py, t), degrees = at(this.turn, t);
    const yaw = ((90 - degrees) * Math.PI) / 180;
    const dx = x - this.x, dy = y - this.y;
    const travelled = Math.hypot(dx, dy);
    const walking = travelled > 1e-5;
    if (walking) {
      // Walking backwards runs the cycle backwards.
      const ahead = dx * Math.sin(yaw) + dy * Math.cos(yaw) >= 0 ? 1 : -1;
      this.phase += ahead * travelled * Math.PI * 2;
    }
    this.x = x;
    this.y = y;
    const turning = Math.abs(degrees - this.turn.to) > 0.5;

    let bendU = -1;
    let grip = this.pkg === "on_robot" ? 1 : 0;
    if (this.handover) {
      const u = (t - this.handover.start) / BEND_MS;
      if (u >= 1) this.handover = null;
      else {
        bendU = u;
        const moved = Math.min(1, Math.max(0, (u - 0.45) / 0.35));
        grip = this.handover.to === 1 ? moved : 1 - moved;
      }
    }

    const state = this.status.state;
    const halted = state === "stopped" || state === "disconnected";
    const anim: Anim = state === "paused" ? "paused" : walking ? "walking" : halted ? "stopped"
      : bendU >= 0 ? "bending" : turning ? "turning"
        : state === "idle" || state === "active" ? "idle" : "expressing";
    const target = this.pose(anim, grip, bendU, reduce);
    const ease = reduce || dt === 0 ? 1 : 1 - Math.exp(-dt / (anim === "walking" || anim === "bending" ? 35 : 90));
    if (!this.frozen) {
      for (const key of Object.keys(target) as (keyof Joints)[]) {
        this.joints[key] += (target[key] - this.joints[key]) * ease;
      }
    }
    const j = this.joints;
    const hipY = Math.max(legHeight(j.legL, j.kneeL), legHeight(j.legR, j.kneeR)) + SOLE;
    return { x, y, yaw, hipY, joints: j, anim, grip, rest: this.pkg === "delivered" ? "house" : "pad" };
  }

  private pose(anim: Anim, grip: number, bendU: number, reduce: boolean): Joints {
    const j = { ...REST };
    const s = this.t / 1000;
    if (anim === "walking" && !reduce) {
      const swing = Math.sin(this.phase), lift = Math.cos(this.phase);
      j.legL = 0.6 * swing;
      j.legR = -0.6 * swing;
      j.kneeL = 0.95 * Math.max(0, lift);
      j.kneeR = 0.95 * Math.max(0, -lift);
      j.armL = -0.5 * swing;
      j.armR = 0.5 * swing;
      j.elbowL = j.elbowR = 0.35;
      j.bend = 0.07;
    } else if (anim === "turning" && !reduce) {
      const step = Math.sin(s * 11);
      j.kneeL = 0.7 * Math.max(0, step);
      j.kneeR = 0.7 * Math.max(0, -step);
      j.legL = j.kneeL * 0.45;
      j.legR = j.kneeR * 0.45;
    } else if (anim === "stopped") {
      j.outL = j.outR = 0.35;
      j.nod = 0.12;
    } else if (anim === "idle" && !reduce) {
      j.nod = 0.03 * Math.sin(s * 1.6);
      j.turnHead = 0.25 * Math.sin(s * 0.45);
      j.outL = j.outR = 0.1 + 0.02 * Math.sin(s * 1.6);
    } else if (anim === "expressing" && !reduce) {
      this.express(j, s);
    }
    if (grip > 0) { // both arms hold the box in front of the chest
      for (const [arm, elbow, out] of [["armL", "elbowL", "outL"], ["armR", "elbowR", "outR"]] as const) {
        j[arm] += (0.45 - j[arm]) * grip;
        j[elbow] += (1.15 - j[elbow]) * grip;
        j[out] += (0.03 - j[out]) * grip;
      }
    }
    if (bendU >= 0) {
      const k = Math.sin(Math.PI * Math.min(1, bendU));
      j.bend = 0.85 * k;
      j.legL = j.legR = 0.75 * k;
      j.kneeL = j.kneeR = 1.35 * k;
      j.armL = j.armR = 0.45 * grip + 0.55 * k;
      j.elbowL = j.elbowR = 0.3 + 0.6 * grip * (1 - k);
      j.nod = 0.3 * k;
    }
    return j;
  }

  private express(j: Joints, s: number): void {
    const wave = Math.sin(s * 9);
    switch (this.status.action) {
      case "greet": case "attention":
        j.armR = 2.7; j.elbowR = 0.5 + 0.35 * wave; j.outR = 0.25; break;
      case "happy": case "celebrate":
        j.armL = j.armR = 2.8; j.outL = j.outR = 0.45; j.lift = 0.12 * Math.abs(Math.sin(s * 7)); break;
      case "dance":
        j.sway = 0.18 * Math.sin(s * 6); j.armL = 1.2 + wave; j.armR = 1.2 - wave; j.elbowL = j.elbowR = 1.2; break;
      case "disappointed":
        j.nod = 0.5; j.bend = 0.22; break;
      case "confirm":
        j.nod = 0.25 + 0.25 * Math.sin(s * 10); break;
      default: break;
    }
  }
}
