import { ImmersiveStage } from "../../components/immersive/ImmersiveStage";
import { PredictionHistory } from "../../components/history/PredictionHistory";
import { CommandHistory } from "../../components/history/CommandHistory";
import { DeliveryControls } from "../../components/robot/DeliveryControls";
import { SimulationViewport } from "../../components/robot/SimulationViewport";
import { StopButton } from "../../components/robot/StopControls";
import { useRobotPose } from "../../components/robot/useRobotPose";
import { renderStats } from "../../components/robot/three/renderStats";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, predictionHistoryStore, robotStore } from "../../lib/stores/stores";
import { CameraPanel } from "./CameraPanel";
import { ImmersiveCamera } from "./ImmersiveCamera";
import { ConnectPanel, LiveCameraPanel, LivePerformance } from "./Live";
import { DeliveryGuide, GestureControlSettings, InteractionStatus, useDeliveryGestures } from "./GestureControl";
import { Readout } from "./Readout";
import { DestinationPicker, NowCard } from "./SidePanels";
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

function RobotStatusCard() {
  const { words } = useRobotPose();
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const carrying = mission?.package === "on_robot";
  return (
    <Panel title="Robot" aside={<StatusBadge tone={words.startsWith("Stopped") ? "error" : "info"}>{words}</StatusBadge>}>
      <p className="mb-3 text-sm">Package: <strong data-testid="package-status">
        {!mission ? "Mission needs the backend" : carrying ? "Carrying" : mission.package === "delivered" ? "Delivered" : "Waiting at pickup"}
      </strong></p>
      <StopButton className="w-full" />
    </Panel>
  );
}

function RenderMeasure() {
  const stats = useStore(renderStats);
  return (
    <p className="text-sm" data-testid="render-stats">3D view: {stats
      ? `${stats.fps} frames per second, ${stats.renderMs} ms to draw a frame, ${stats.calls} draw calls`
      : "not measured"}</p>
  );
}

export function Component() {
  const live = useStore(linkStore, isLive);
  useDeliveryGestures();
  return (
    <>
      {live ? (
        <p className="border-l-3 border-info py-1 pl-3 text-sm">
          <strong>Live.</strong> Joint walks while you hold a gesture and stops when you take your hand away. An open hand is the emergency stop.
        </p>
      ) : (
        <>
          <p className="border-l-3 border-info py-1 pl-3 text-sm">
            <strong>Simulation.</strong> Until the camera is connected, every gesture and score here is chosen by you.
          </p>
          <ConnectPanel />
        </>
      )}
      <div className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_21rem]">
        <Panel title="Neighborhood delivery" aside={<StatusBadge tone="info">{live ? "Virtual" : "Simulated"}</StatusBadge>} flush>
          <ImmersiveStage label="neighborhood" camera={<ImmersiveCamera />}
            dock={<div className="rounded-xl border border-line bg-surface/90 backdrop-blur-sm"><DeliveryControls /></div>}>
            <SimulationViewport />
          </ImmersiveStage>
          <DeliveryControls />
        </Panel>
        <div className="grid min-w-0 gap-4 md:max-lg:grid-cols-2">
          {live ? <LiveCameraPanel compact /> : <CameraPanel />}
          <Panel title="Your gesture">
            <div className="grid gap-3">
              <NowCard />
              {live && <InteractionStatus />}
            </div>
          </Panel>
          <Panel title="Destination"><DestinationPicker /></Panel>
          <RobotStatusCard />
          <Panel title="Gesture guide"><DeliveryGuide /></Panel>
        </div>
      </div>
      {!live && <SimulatorPanel />}
      <details className="rounded-lg border border-line bg-surface" data-testid="diagnostics">
        <summary className="px-4 py-3 font-semibold">Technical diagnostics</summary>
        <div className="grid gap-4 border-t border-line p-4">
          <RenderMeasure />
          {live && <Panel title="Gesture settings"><GestureControlSettings /></Panel>}
          <Readout />
          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title="Recent events"><CommandHistory /></Panel>
            <Panel title="Prediction history"><PredictionHistory /></Panel>
          </div>
          <Panel title="System performance">{live ? <LivePerformance /> : <Performance />}</Panel>
        </div>
      </details>
    </>
  );
}
