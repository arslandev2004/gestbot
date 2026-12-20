import { CameraOff, Pause, Play, Square } from "lucide-react";
import { immersiveStore } from "../../components/immersive/store";
import { HandDrawing } from "../../components/hand/HandDrawing";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { gestureName } from "../../lib/gestures";
import { cx } from "../../lib/format";
import { simulator } from "../../lib/mock/simulator";
import { useStore } from "../../lib/stores/createStore";
import { predictionStore, sessionStore } from "../../lib/stores/stores";
import { announce, preferenceStore } from "../../lib/stores/ui";

export function SimulatedPreview() {
  const session = useStore(sessionStore);
  const predictions = useStore(predictionStore);
  const skeleton = useStore(preferenceStore, (p) => p.skeleton);
  const hands = predictions.filter((p) => p.label !== null);
  if (session === "off") {
    return (
      <div className="grid justify-items-center gap-2 p-4 text-center">
        <CameraOff className="size-8" aria-hidden />
        <p className="font-semibold">No camera connected</p>
        <p className="text-sm">Connect the camera above, or start a simulation to try the screen.</p>
      </div>
    );
  }
  return (
    <>
      <p className="absolute top-2 left-2 rounded-sm bg-black/70 px-2 py-1 text-xs">Simulation · not video</p>
      {hands.length === 0 ? (
        <p className="p-4 text-center">No hand in the simulated frame</p>
      ) : (
        <div className={cx("absolute inset-0 flex items-center justify-center gap-4 p-6 pt-10", session === "paused" && "opacity-50")}>
          {skeleton ? hands.map((hand) => (
            <HandDrawing key={hand.prediction_id} label={hand.label ?? ""} className="h-full min-w-0 flex-1"
              title={`Placeholder drawing of ${gestureName(hand.label)}`} />
          )) : <p>Skeleton hidden in Settings</p>}
        </div>
      )}
    </>
  );
}

export function CameraPanel() {
  const session = useStore(sessionStore);
  const predictions = useStore(predictionStore);
  const count = predictions.filter((p) => p.label !== null).length;
  const immersive = useStore(immersiveStore);
  return (
    <Panel title="Camera" aside={<StatusBadge tone="off">Camera not connected</StatusBadge>} flush>
      <div className="relative grid aspect-[4/3] w-full place-items-center overflow-hidden bg-well text-on-well">
        {!immersive && <SimulatedPreview />}
      </div>
      <dl className="grid grid-cols-3 gap-2 px-4 py-3 text-sm">
        <div><dt className="text-muted">Hand detection</dt>
          <dd className="font-medium">{session === "off" ? "Off" : `${count} simulated`}</dd></div>
        <div><dt className="text-muted">Frames per second</dt><dd>Not measured</dd></div>
        <div><dt className="text-muted">Inference latency</dt><dd>Not measured</dd></div>
      </dl>
      <div className="flex flex-wrap gap-2 border-t border-line px-4 py-3">
        {session !== "running" && (
          <Button variant="primary" onClick={() => { simulator.startSession(); announce("Simulation started."); }}>
            <Play aria-hidden /> {session === "paused" ? "Continue simulation" : "Start simulation"}
          </Button>
        )}
        <Button disabled={session !== "running"} onClick={() => { simulator.pauseSession(); announce("Simulation paused."); }}>
          <Pause aria-hidden /> Pause
        </Button>
        <Button disabled={session === "off"} onClick={() => { simulator.stopSession(); announce("Simulation ended."); }}>
          <Square aria-hidden /> End simulation
        </Button>
      </div>
    </Panel>
  );
}
