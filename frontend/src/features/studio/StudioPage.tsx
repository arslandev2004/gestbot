import { PredictionHistory } from "../../components/history/PredictionHistory";
import { CommandHistory } from "../../components/history/CommandHistory";
import { RobotButtons } from "../../components/robot/RobotButtons";
import { RobotStage } from "../../components/robot/RobotStage";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, predictionHistoryStore } from "../../lib/stores/stores";
import { CameraPanel } from "./CameraPanel";
import { ConnectPanel, LiveCameraPanel, LivePerformance } from "./Live";
import { Readout } from "./Readout";
import { SimulatorPanel } from "./SimulatorPanel";

function Performance() {
  const count = useStore(predictionHistoryStore, (h) => h.length);
  return (
    <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
      <div><dt className="text-muted">Frames per second</dt><dd className="font-medium">Not measured</dd></div>
      <div><dt className="text-muted">Latency</dt><dd className="font-medium">Not measured</dd></div>
      <div><dt className="text-muted">Predictions kept</dt><dd className="font-medium tabular-nums">{count} of 50</dd></div>
      <div><dt className="text-muted">Source</dt><dd className="font-medium">Simulation</dd></div>
    </dl>
  );
}

export function Component() {
  const live = useStore(linkStore, isLive);
  return (
    <>
      {live ? (
        <p className="border-l-3 border-info py-1 pl-3 text-sm">
          <strong>Live.</strong> The picture and results come from your camera through the local backend.
          Hold a gesture briefly to make Joint act. The Stop gesture stops it at once; a Fist only pauses it, and OK continues.
        </p>
      ) : (
        <>
          <p className="border-l-3 border-info py-1 pl-3 text-sm">
            <strong>Simulation.</strong> Until the camera is connected, every gesture and score here is chosen by you.
          </p>
          <ConnectPanel />
        </>
      )}
      <div className="grid min-w-0 gap-4 lg:grid-cols-2">
        <div className="order-1 grid min-w-0">{live ? <LiveCameraPanel /> : <CameraPanel />}</div>
        <div className="order-3 grid min-w-0 lg:order-2">
          <Panel title="Virtual robot: Joint" aside={<StatusBadge tone="info">{live ? "Virtual" : "Simulated"}</StatusBadge>} flush>
            <RobotStage className="flex-1" />
            <RobotButtons />
          </Panel>
        </div>
        <div className="order-2 min-w-0 lg:order-3 lg:col-span-2"><Readout /></div>
      </div>
      {!live && <SimulatorPanel />}
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Recent events"><CommandHistory /></Panel>
        <Panel title="Prediction history"><PredictionHistory /></Panel>
      </div>
      <Panel title="System performance">{live ? <LivePerformance /> : <Performance />}</Panel>
    </>
  );
}
