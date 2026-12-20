/* The same rules as backend/app/services/robot_state_service.py, as a pure
   function. Only the simulator uses this; with the backend, the server decides. */
import type { Heading, RobotState, RobotStatus } from "../../types/api";
import { COMMAND_NAMES, type RobotCommand } from "../gestures";

export const HALTED: readonly RobotState[] = ["stopped", "disconnected"];
export const isEngaged = (state: RobotState) => state !== "idle" && !HALTED.includes(state);

const HEADINGS: readonly Heading[] = ["up", "right", "down", "left"]; // clockwise
const STEPS = { up: [0, -1], right: [1, 0], down: [0, 1], left: [-1, 0] } as const;
export const GRID = 2;
export const MOVE_MS = [1100, 750, 500] as const;
export const ROTATE_MS = [900, 650, 500] as const;
export const IDLE_AFTER_MS = 5000;

const EXPRESSIONS = {
  happy: ["happy", 2500], disappointed: ["disappointed", 2500], celebrate: ["celebrating", 2500],
  greet: ["greeting", 2500], dance: ["dancing", 2500], attention: ["attention", 2500], confirm: ["active", 1200],
} as const;

export interface Outcome {
  done: boolean;
  message: string;
  change: Partial<RobotStatus>;
  duration?: number; // the action ends by itself after this long
}

const refused = (message: string): Outcome => ({ done: false, message, change: {} });

/* "stop", "pause" and "resume_pause" are handled by the simulator, which owns the timers. */
export function apply(status: RobotStatus,
  command: Exclude<RobotCommand, "stop" | "pause" | "resume_pause">): Outcome {
  const name = COMMAND_NAMES[command];
  if (status.latched) return refused(`${name} ignored: the robot is stopped. Press Resume robot.`);
  if (command === "mute") {
    return { done: true, message: status.muted ? "Sound on" : "Muted", change: { muted: !status.muted } };
  }
  if (command === "faster" || command === "slower") {
    const speed = status.speed + (command === "faster" ? 1 : -1);
    if (speed < 1 || speed > 3) return refused(`${name} ignored: speed ${status.speed} is the limit`);
    return { done: true, message: `Speed ${speed} of 3`, change: { speed: speed as 1 | 2 | 3 } };
  }
  if (status.state === "paused") return refused(`${name} ignored: the robot is paused. Press Continue.`);
  if (command === "start") return { done: true, message: "Started", change: { state: "active", action: null } };
  const level = status.speed - 1;
  if (command === "forward" || command === "backward") {
    const way = command === "forward" ? 1 : -1; // backward keeps facing the same way
    const [dx, dy] = STEPS[status.heading];
    const position = { x: status.position.x + way * dx, y: status.position.y + way * dy };
    if (Math.max(Math.abs(position.x), Math.abs(position.y)) > GRID) {
      return refused(`${name} ignored: at the edge of the area`);
    }
    const message = way < 0 ? `Stepping back, still facing ${status.heading}` : `Moving one step ${status.heading}`;
    return { done: true, message, duration: MOVE_MS[level] ?? MOVE_MS[1],
      change: { state: "moving", action: command, position } };
  }
  if (command === "home") {
    if (status.position.x === 0 && status.position.y === 0) return refused("Return ignored: already at the centre");
    return { done: true, message: "Going back to the centre", duration: MOVE_MS[level] ?? MOVE_MS[1],
      change: { state: "moving", action: command, position: { x: 0, y: 0 } } };
  }
  if (command === "rotate" || command === "rotate_left" || command === "rotate_180") {
    const turn = command === "rotate" ? 1 : command === "rotate_180" ? 2 : 3; // three quarter turns right is one left
    const heading = HEADINGS[(HEADINGS.indexOf(status.heading) + turn) % 4] ?? "up";
    return { done: true, message: command === "rotate_180" ? `Turned around to face ${heading}` : `Turned to face ${heading}`,
      duration: (ROTATE_MS[level] ?? ROTATE_MS[1]) * (command === "rotate_180" ? 2 : 1),
      change: { state: "rotating", action: command, heading } };
  }
  if (command === "pickup" || command === "deliver" || command === "return_depot") return refused(`${name} needs the connected backend`);
  const [state, duration] = EXPRESSIONS[command];
  return { done: true, message: name, duration, change: { state, action: command } };
}
