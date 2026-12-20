import { useCallback } from "react";
import { backend } from "../../lib/backend/client";
import type { RobotCommand } from "../../lib/gestures";
import { simulator } from "../../lib/mock/simulator";
import type { GestroClient } from "../../lib/realtime/client";
import { isLive, linkStore } from "../../lib/stores/stores";
import { announce, notify } from "../../lib/stores/ui";

const client = (): GestroClient => (isLive(linkStore.get()) ? backend : simulator);

/* The one place the interface sends commands: to the backend when connected. */
export function useRobotActions() {
  const stop = useCallback(() => {
    const target = client();
    target.stopRobot().then(
      () => announce(target.mode === "backend" ? "Robot stopped." : "Simulated robot stopped.", true),
      (error: Error) => notify(`Stop was not confirmed. ${error.message}`, "error"),
    );
  }, []);
  const resume = useCallback(() => {
    client().resumeRobot().then(
      () => announce("Robot released."),
      (error: Error) => notify(`Resume failed. ${error.message}`, "error"),
    );
  }, []);
  const reset = useCallback(() => {
    client().resetRobot().then(
      () => announce("Robot reset to the start."),
      (error: Error) => notify(error.message, "error"),
    );
  }, []);
  const run = useCallback((command: RobotCommand) => {
    if (!isLive(linkStore.get())) {
      if (command === "pickup" || command === "deliver" || command === "return_depot") {
        announce("Package delivery needs the connected backend. Connect first.");
        return;
      }
      announce(simulator.command(command, "button"));
      return;
    }
    backend.command(command).then(
      (result) => announce(result.last_action?.message ?? ""),
      (error: Error) => notify(error.message, "error"),
    );
  }, []);
  return { stop, resume, reset, run };
}
