/* The Package Delivery gestures: what each one does, how to make it, and when it can work. Mirrors
   configs/delivery_gestures.json (a test compares them); the backend decides everything, this only explains. */
import type { RobotStatus } from "../types/api";
import type { RobotCommand } from "./gestures";

export interface DeliveryAction {
  id: string;
  command: RobotCommand;
  gestures: string[]; // model labels that all mean this action, the first one is drawn largest
  name: string;
  how: string;
}

export const DELIVERY_ACTIONS: readonly DeliveryAction[] = [
  { id: "forward", command: "forward", gestures: ["like"], name: "Move forward", how: "Thumbs up. Keep it up to keep walking." },
  { id: "backward", command: "backward", gestures: ["dislike"], name: "Move backward", how: "Thumbs down. Keep it down to keep stepping back." },
  { id: "left", command: "rotate_left", gestures: ["one"], name: "Turn left 90°", how: "Raise one finger." },
  { id: "right", command: "rotate", gestures: ["peace", "two_up"], name: "Turn right 90°", how: "Raise two fingers, apart or together." },
  { id: "around", command: "rotate_180", gestures: ["three", "three2"], name: "Turn around 180°", how: "Raise three fingers." },
  { id: "pickup", command: "pickup", gestures: ["fist"], name: "Pick up package", how: "Close your hand into a fist, inside the teal pickup zone." },
  { id: "deliver", command: "deliver", gestures: ["ok"], name: "Drop and confirm delivery", how: "Make an OK sign on the chosen house's orange spot." },
  { id: "depot", command: "return_depot", gestures: ["call"], name: "Return to depot", how: "Thumb and little finger out, like a phone. Hold it a moment." },
  { id: "stop", command: "stop", gestures: ["palm", "stop"], name: "Emergency STOP", how: "Show an open hand. Works at any time." },
];

/* label -> command, as the backend maps them while Package Delivery is on. */
export const DELIVERY_MAPPING: Readonly<Record<string, RobotCommand>> = Object.fromEntries(
  DELIVERY_ACTIONS.flatMap((a) => a.gestures.map((g) => [g, a.command])));

export interface Availability { ok: boolean; reason: string }

/* Whether an action can work right now, and if not, why. Pure; the same rules the backend enforces. */
export function availability(action: DeliveryAction, robot: Pick<RobotStatus, "state" | "latched" | "position" | "mission">): Availability {
  const m = robot.mission ?? null;
  if (action.id === "stop") return { ok: true, reason: "Always available" };
  if (robot.latched) return { ok: false, reason: "Stopped: press Resume robot" };
  if (robot.state === "paused") return { ok: false, reason: "Paused: press Continue" };
  if (m?.returning) return { ok: false, reason: "Driving back to the depot" };
  if (action.id === "pickup") {
    if (!m) return { ok: false, reason: "Needs the connected backend" };
    if (m.package === "delivered") return { ok: false, reason: "Already delivered" };
    if (m.package === "on_robot") return { ok: false, reason: "Package is on the tray" };
    return m.can_pickup ? { ok: true, reason: "You are at the package" } : { ok: false, reason: "Drive into the teal pickup zone first" };
  }
  if (action.id === "deliver") {
    if (!m) return { ok: false, reason: "Needs the connected backend" };
    if (m.package === "delivered") return { ok: false, reason: "Already delivered" };
    if (m.package !== "on_robot") return { ok: false, reason: "Pick up the package first" };
    return m.can_deliver ? { ok: true, reason: "You are at the destination" } : { ok: false, reason: `Drive to house ${m.destination ?? 3}'s orange spot` };
  }
  if (action.id === "depot") {
    if (!m) return { ok: false, reason: "Needs the connected backend" };
    if (m.package === "on_robot") return { ok: false, reason: "Deliver the package first" };
    if (m.can_return === false) return { ok: false, reason: "Already at the depot" };
    return { ok: true, reason: "Drives back around the obstacles" };
  }
  return { ok: true, reason: "Available" };
}

/* The one action the person should most likely do next, or null. */
export function nextAction(robot: Pick<RobotStatus, "latched" | "mission">): string | null {
  const m = robot.mission;
  if (!m || robot.latched) return null;
  if (m.can_deliver) return "deliver";
  if (m.can_pickup) return "pickup";
  if (m.state === "delivery_completed" && m.can_return) return "depot";
  return null;
}
