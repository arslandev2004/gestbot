import { lazy, Suspense, useCallback, useState } from "react";
import { CommandHistory } from "../../components/history/CommandHistory";
import { ImmersiveStage } from "../../components/immersive/ImmersiveStage";
import { immersiveStore } from "../../components/immersive/store";
import { useRobotPose } from "../../components/robot/useRobotPose";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { Switch } from "../../components/ui/Switch";
import { cx } from "../../lib/format";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, manualOverrideStore, robotStore } from "../../lib/stores/stores";
import { ImmersiveCamera } from "../studio/ImmersiveCamera";
import { Actions, DPad, Expressions, Heading, Release, SpeedSlider } from "./ControlPad";

const HumanoidStage = lazy(() => import("../../components/robot/three/HumanoidStage"));
const supported = () => typeof window !== "undefined" && "WebGL2RenderingContext" in window;

/* What the robot is doing, laid over the picture. The fullscreen overlay has its own, so this steps aside there. */
function StageStatus() {
  const { words } = useRobotPose();
  const { position, heading, muted } = useStore(robotStore);
  const immersive = useStore(immersiveStore);
  if (immersive) return null;
  return (
    <div className="pointer-events-none absolute bottom-3 left-3 flex max-w-[calc(100%-1.5rem)] flex-wrap items-center gap-2 text-sm">
      <p className="pointer-events-auto rounded-full border border-line bg-surface/85 px-3 py-1 backdrop-blur-sm" aria-live="polite">
        <span className="text-muted">Now: </span><strong data-testid="robot-state">{words}</strong>
      </p>
      <p className="rounded-full border border-line bg-surface/85 px-3 py-1 text-muted tabular-nums backdrop-blur-sm max-sm:hidden">
        Facing {heading} · <span data-testid="robot-position" data-x={position.x} data-y={position.y}>Cell {position.x}, {position.y}</span>
      </p>
      {muted && <p className="rounded-full border border-warning bg-surface/85 px-3 py-1 font-medium text-warning backdrop-blur-sm">Sound off</p>}
    </div>
  );
}

function Stage() {
  const [three, setThree] = useState(supported);
  const fail = useCallback(() => setThree(false), []);
  const immersive = useStore(immersiveStore);
  return (
    <div className={cx("relative w-full", immersive ? "h-full" : "h-[clamp(20rem,calc(100vh-17rem),38rem)] max-sm:h-80")}
      style={{ background: "radial-gradient(ellipse at 50% 30%, color-mix(in srgb, var(--color-stage) 80%, var(--color-primary)), var(--color-stage) 72%)" }}>
      {three ? (
        <Suspense fallback={<p className="grid size-full place-items-center text-muted">Building the robot…</p>}>
          <HumanoidStage onFailure={fail} />
        </Suspense>
      ) : <p className="grid size-full place-items-center p-6 text-center text-muted">This browser cannot draw the 3D robot (WebGL2 is needed). The controls still work.</p>}
      <StageStatus />
    </div>
  );
}

/* The compact controls that float over the robot in fullscreen. */
function Dock() {
  return (
    <div className="flex max-w-full flex-wrap items-center justify-center gap-x-6 gap-y-3 rounded-2xl border border-line bg-surface/90 p-3 shadow-2 backdrop-blur-sm">
      <DPad />
      <div className="grid w-56 gap-3"><SpeedSlider /></div>
      <Expressions className="w-80 [&_button]:min-h-12 [&_button]:text-xs" />
    </div>
  );
}

export function Component() {
  const live = useStore(linkStore, isLive);
  const override = useStore(manualOverrideStore);
  return (
    <div className="grid min-w-0 items-start gap-4 xl:grid-cols-[minmax(0,1fr)_24rem]">
      <div className="grid min-w-0 gap-4">
        <Panel title="Gestro" flush aside={<StatusBadge tone={live ? "ok" : "info"}>{live ? "Connected" : "Practice mode"}</StatusBadge>}>
          <ImmersiveStage label="robot" camera={<ImmersiveCamera />} dock={<Dock />}>
            <Stage />
          </ImmersiveStage>
        </Panel>
        <details className="rounded-lg border border-line bg-surface" data-testid="robot-activity">
          <summary className="px-4 py-3 font-semibold">Recent activity</summary>
          <div className="border-t border-line px-4 py-2"><CommandHistory limit={8} /></div>
        </details>
      </div>
      <Panel title="Controls">
        <div className="grid gap-5">
          <Release />
          <section className="grid gap-3" aria-label="Movement">
            <Heading>Movement</Heading>
            <div className="flex flex-wrap items-center gap-x-5 gap-y-4">
              <DPad />
              <div className="grid min-w-40 flex-1 gap-3"><SpeedSlider /></div>
            </div>
          </section>
          <section className="grid gap-3" aria-label="Expressions"><Heading>Expressions</Heading><Expressions /></section>
          <section className="grid gap-3" aria-label="Actions"><Heading>Actions</Heading><Actions /></section>
          {!live && (
            <Switch label="Manual override" checked={override} onChange={(value) => manualOverrideStore.set(value)}
              hint="Use the buttons only. Practice gestures are ignored; a stop gesture still stops the robot." />
          )}
        </div>
      </Panel>
    </div>
  );
}
