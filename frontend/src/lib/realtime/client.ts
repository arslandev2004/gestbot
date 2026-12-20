import type { RobotCommandResult, ServerEvent } from "../../types/api";

/* What the interface needs from a source of data. The simulator implements it
   now. Task 4 adds an implementation that uses the REST endpoints and /ws/events;
   see docs/frontend_architecture.md for the open authentication question. */
export interface GestroClient {
  readonly mode: "simulation" | "backend";
  subscribe(listener: (event: ServerEvent) => void): () => void;
  stopRobot(): Promise<RobotCommandResult>;
  resumeRobot(): Promise<RobotCommandResult>;
  /* Back to the start; refused while stopped (only Resume releases a stop). */
  resetRobot(): Promise<RobotCommandResult>;
}
