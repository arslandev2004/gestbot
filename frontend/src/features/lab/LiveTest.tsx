/* Free testing with the camera: the real robot responds. Nothing is scored. */
import { CommandHistory } from "../../components/history/CommandHistory";
import { RobotButtons } from "../../components/robot/RobotButtons";
import { RobotStage } from "../../components/robot/RobotStage";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { LiveCameraPanel } from "../studio/Live";
import { Readout } from "../studio/Readout";
import { NeedsBackend, Source } from "./shared";

export function LiveTest() {
  return (
    <NeedsBackend>
      <div className="grid min-w-0 gap-4">
        <Source title="Live, real predictions">
          Make gestures and watch what Joint does. Nothing here is counted as accuracy; use Guided test for that.
        </Source>
        <div className="grid min-w-0 gap-4 lg:grid-cols-2">
          <LiveCameraPanel />
          <Panel title="Virtual robot: Joint" aside={<StatusBadge tone="info">Virtual</StatusBadge>} flush>
            <RobotStage className="flex-1" />
            <RobotButtons />
          </Panel>
        </div>
        <Readout />
        <Panel title="Commands the robot received"><CommandHistory /></Panel>
      </div>
    </NeedsBackend>
  );
}
