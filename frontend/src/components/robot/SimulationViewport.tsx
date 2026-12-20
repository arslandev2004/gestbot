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
    <div className={immersive ? "relative h-full" : "relative"}>
      <Suspense fallback={<p className="grid h-72 place-items-center text-muted">Building the neighborhood…</p>}>
        <Neighborhood3D onFailure={fail} />
      </Suspense>
      <MissionStrip hud />
      {!immersive && <RobotLine />}
      {!immersive && <ReleaseNotice />}
    </div>
  );
}

function RobotLine() {
  const { words } = useRobotPose();
  const { position, heading, muted } = useStore(robotStore);
  return (
    <p className="pointer-events-none absolute right-3 bottom-3 flex flex-wrap items-center gap-2 rounded-full border border-line bg-surface/85 px-3 py-1 text-xs tabular-nums backdrop-blur-sm max-sm:hidden">
      <strong data-testid="robot-state">{words}</strong>
      <span className="text-muted">Facing {heading} · <span data-testid="robot-cell">Cell {position.x}, {position.y}</span></span>
      {muted && <span className="font-semibold text-warning">Muted</span>}
    </p>
  );
}
