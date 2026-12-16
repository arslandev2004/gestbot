import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import type { RobotState } from "../../types/api";
import type { Pose } from "./RobotFigure";

export const STATE_WORDS: Record<RobotState, string> = {
  idle: "Idle", active: "Active", moving: "Moving forward", rotating: "Rotating", happy: "Happy",
  disappointed: "Sad", celebrating: "Celebrating", dancing: "Dancing", attention: "Attention", greeting: "Saying hello",
  paused: "Paused", stopped: "Stopped", disconnected: "Stopped: connection lost",
};

const POSES: Record<RobotState, Pose> = {
  idle: "idle", active: "idle", moving: "forward", rotating: "rotate", happy: "happy",
  disappointed: "disappointed", celebrating: "celebrate", dancing: "dance", attention: "attention", greeting: "greet",
  paused: "paused", stopped: "stopped", disconnected: "stopped",
};

/* The pose follows the state the backend (or the simulator) reports. */
export function useRobotPose(): { pose: Pose; words: string } {
  const state = useStore(robotStore, (r) => r.state);
  const action = useStore(robotStore, (r) => r.action);
  if (action === "confirm" && state === "active") return { pose: "confirm", words: "Nodding yes" };
  let words = STATE_WORDS[state];
  if (state === "moving" && action === "backward") words = "Moving backward";
  if (state === "moving" && action === "home") words = "Returning to centre";
  return { pose: POSES[state], words };
}
