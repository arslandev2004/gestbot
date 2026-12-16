/* Start, pause and speed: controls that should never depend on a gesture. */
import { Minus, Pause, Play, Plus } from "lucide-react";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import { Button } from "../ui/Button";
import { useRobotActions } from "./useRobotActions";

export function RobotButtons() {
  const { state, latched, speed } = useStore(robotStore);
  const { run, resume } = useRobotActions();
  const engaged = !latched && state !== "idle" && state !== "paused";
  return (
    <div className="flex flex-wrap items-center gap-2 border-t border-line px-4 py-3">
      {state === "paused" ? (
        <Button variant="primary" onClick={resume}><Play aria-hidden /> Continue</Button>
      ) : (
        <Button variant="primary" disabled={state !== "idle"} onClick={() => run("start")}>
          <Play aria-hidden /> Start robot
        </Button>
      )}
      <Button disabled={!engaged} onClick={() => run("pause")}><Pause aria-hidden /> Pause robot</Button>
      <span className="ml-auto flex items-center gap-2">
        <Button className="min-w-11 px-0" aria-label="Slower" disabled={latched || speed === 1}
          onClick={() => run("slower")}><Minus aria-hidden /></Button>
        <span className="text-sm tabular-nums">Speed {speed}</span>
        <Button className="min-w-11 px-0" aria-label="Faster" disabled={latched || speed === 3}
          onClick={() => run("faster")}><Plus aria-hidden /></Button>
      </span>
    </div>
  );
}
