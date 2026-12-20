/* Manual test controls for the delivery robot. They use the same commands as everything else; a stop is
   never released here except by Resume. */
import { ArrowDown, FlipHorizontal2, Home, PackageCheck, PackageOpen, ArrowUp, Octagon, Pause, Play, RotateCcw, RotateCw, RefreshCcw } from "lucide-react";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import { Button } from "../ui/Button";
import { useRobotActions } from "./useRobotActions";

export function DeliveryControls() {
  const { state, latched, speed } = useStore(robotStore);
  const { run, stop, resume, reset } = useRobotActions();
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const paused = state === "paused";
  const locked = latched || paused;
  const engaged = !latched && state !== "idle" && !paused;
  return (
    <div className="grid gap-3 border-t border-line px-4 py-3" data-testid="delivery-controls">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div role="group" aria-label="Move and turn" className="grid grid-cols-3 gap-1.5">
          <span />
          <Button aria-label="Go forward" title="Go forward" disabled={locked} onClick={() => run("forward")}><ArrowUp aria-hidden /></Button>
          <span />
          <Button aria-label="Turn left" title="Turn left" disabled={locked} onClick={() => run("rotate_left")}><RotateCcw aria-hidden /></Button>
          <Button aria-label="Go backward" title="Go backward" disabled={locked} onClick={() => run("backward")}><ArrowDown aria-hidden /></Button>
          <Button aria-label="Turn right" title="Turn right" disabled={locked} onClick={() => run("rotate")}><RotateCw aria-hidden /></Button>
          <Button aria-label="Turn around" title="Turn around 180 degrees" disabled={locked} onClick={() => run("rotate_180")}><FlipHorizontal2 aria-hidden /></Button>
        </div>
        <div className="grid flex-1 gap-2">
          <div className="flex flex-wrap gap-2">
            {paused ? (
              <Button variant="primary" onClick={resume}><Play aria-hidden /> Continue</Button>
            ) : (
              <Button variant="primary" disabled={state !== "idle"} onClick={() => run("start")}><Play aria-hidden /> Start robot</Button>
            )}
            <Button disabled={!engaged} onClick={() => run("pause")}><Pause aria-hidden /> Pause robot</Button>
            <Button variant="danger" onClick={stop} aria-keyshortcuts="Control+."><Octagon aria-hidden /> Stop robot</Button>
            <Button disabled={latched || !mission} variant={mission?.can_pickup ? "primary" : undefined} onClick={() => run("pickup")}
              title={mission ? "Pick up the package (only in the teal zone)" : "Connect the backend to run the mission"}><PackageOpen aria-hidden /> Pick up</Button>
            <Button disabled={latched || !mission} variant={mission?.can_deliver ? "primary" : undefined} onClick={() => run("deliver")}
              title={mission ? "Deliver the package (only on the orange spot)" : "Connect the backend to run the mission"}><PackageCheck aria-hidden /> Deliver</Button>
            <Button disabled={latched || !mission} variant={mission?.can_return && mission.state === "delivery_completed" ? "primary" : undefined} onClick={() => run("return_depot")}
              title={mission ? "Drive back to the depot (not while carrying the package)" : "Connect the backend to run the mission"}><Home aria-hidden /> Return to depot</Button>
            <Button onClick={reset} title="Robot, package and counters back to the start"><RefreshCcw aria-hidden /> Reset mission</Button>
          </div>
          <div className="flex items-center gap-2 text-sm">
            <Button className="min-w-11 px-0" aria-label="Slower" disabled={latched || speed === 1} onClick={() => run("slower")}>−</Button>
            <span className="tabular-nums">Speed {speed} of 3</span>
            <Button className="min-w-11 px-0" aria-label="Faster" disabled={latched || speed === 3} onClick={() => run("faster")}>+</Button>
            <span className="ml-auto text-xs text-muted">Stop is instant. Only Resume releases it.</span>
          </div>
        </div>
      </div>
    </div>
  );
}
