import { ArrowUp, VolumeX } from "lucide-react";
import { cx } from "../../lib/format";
import { MOVE_MS } from "../../lib/mock/robotMachine";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import { RobotFigure } from "./RobotFigure";
import { ReleaseNotice } from "./StopControls";
import { useRobotPose } from "./useRobotPose";

const TURN = { up: 0, right: 90, down: 180, left: 270 };
const SPOTS = [-2, -1, 0, 1, 2];
/* One grid step, as a share of the stage, so it fits any screen. */
const STEP_X = 14;
const STEP_Y = 8;

export function RobotStage({ className }: { className?: string }) {
  const { pose, words } = useRobotPose();
  const { speed, muted, position, heading } = useStore(robotStore);
  return (
    <>
      <div className={cx("grid w-full place-items-center overflow-hidden bg-stage", className)}>
        <div className="relative h-72 w-full md:h-80">
          {/* The five-by-five area the robot can move in. */}
          <div aria-hidden className="absolute inset-0">
            {SPOTS.map((x) => SPOTS.map((y) => (
              <span key={`${x},${y}`} className="absolute size-1 rounded-full bg-edge opacity-50"
                style={{ left: `${50 + x * STEP_X}%`, top: `${72 + y * STEP_Y}%` }} />
            )))}
          </div>
          <div className="robot-travel absolute inset-0" data-testid="robot-position"
            data-x={position.x} data-y={position.y}
            style={{ transform: `translate(${position.x * STEP_X}%, ${position.y * STEP_Y}%)`,
              transitionDuration: `${MOVE_MS[speed - 1]}ms` }}>
            <div className="absolute inset-x-0 top-[18%] h-[62%]">
              <RobotFigure pose={pose} label={words} muted={muted} />
            </div>
          </div>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3">
        <p>State: <strong data-testid="robot-state">{words}</strong></p>
        <p className="flex flex-wrap items-center gap-3 text-muted tabular-nums">
          <span className="inline-flex items-center gap-1">
            <ArrowUp className="size-4" aria-hidden style={{ transform: `rotate(${TURN[heading]}deg)` }} />
            Facing {heading}
          </span>
          <span>Speed {speed} of 3</span>
          {muted && (
            <span className="inline-flex items-center gap-1 font-semibold text-warning">
              <VolumeX className="size-4" aria-hidden /> Muted
            </span>
          )}
        </p>
      </div>
      <ReleaseNotice />
    </>
  );
}
