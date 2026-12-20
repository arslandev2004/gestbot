/* The 3D neighborhood where the browser can draw it; otherwise the flat floor. */
import { lazy, Suspense, useCallback, useState } from "react";
import { immersiveStore } from "../immersive/store";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import { DeliveryStage } from "./DeliveryStage";
import { MissionStrip } from "./MissionOverlay";
import { ReleaseNotice } from "./StopControls";
import { useRobotPose } from "./useRobotPose";

const Neighborhood3D = lazy(() => import("./three/Neighborhood3D"));
const supported = () => typeof window !== "undefined" && "WebGL2RenderingContext" in window;

export function SimulationViewport() {
  const [three, setThree] = useState(supported);
  const fail = useCallback(() => setThree(false), []);
  const immersive = useStore(immersiveStore);
  if (!three) return <DeliveryStage className={immersive ? "h-full bg-stage" : "bg-stage"} />;
  return (
    <div className={immersive ? "h-full" : undefined}>
      <Suspense fallback={<p className="grid h-72 place-items-center text-muted">Building the neighborhood…</p>}>
        <Neighborhood3D onFailure={fail} />
      </Suspense>
      {!immersive && <><MissionStrip /><RobotLine /><ReleaseNotice /></>}
    </div>
  );
}

function RobotLine() {
  const { words } = useRobotPose();
  const { position, heading, speed, muted } = useStore(robotStore);
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
      <p>State: <strong data-testid="robot-state">{words}</strong></p>
      <p className="flex flex-wrap items-center gap-3 text-muted tabular-nums">
        <span>Facing {heading}</span><span>Speed {speed} of 3</span>
        <span data-testid="robot-cell">Cell {position.x}, {position.y}</span>
        {muted && <span className="font-semibold text-warning">Muted</span>}
      </p>
    </div>
  );
}
