import { ArrowDown, ArrowUp, LocateFixed, Pause, Play, RotateCcw, RotateCw } from "lucide-react";
import type { ReactNode } from "react";
import { CommandHistory } from "../../components/history/CommandHistory";
import { RobotStage } from "../../components/robot/RobotStage";
import { StopButton } from "../../components/robot/StopControls";
import { useRobotActions } from "../../components/robot/useRobotActions";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { Switch } from "../../components/ui/Switch";
import { COMMAND_NAMES, type RobotCommand } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, manualOverrideStore, robotStore } from "../../lib/stores/stores";

const EMOTIONS: RobotCommand[] = ["greet", "happy", "disappointed", "celebrate", "dance"];

const Group = ({ title, children }: { title: string; children: ReactNode }) => (
  <fieldset className="grid gap-2">
    <legend className="mb-2 font-semibold">{title}</legend>
    <div className="flex flex-wrap gap-2">{children}</div>
  </fieldset>
);

function Controls({ live }: { live: boolean }) {
  const { state, latched, speed, muted } = useStore(robotStore);
  const override = useStore(manualOverrideStore);
  const { run, resume } = useRobotActions();
  const locked = latched || state === "paused";
  return (
    <div className="grid gap-5">
      {locked && (
        <p id="locked" className="text-sm text-warning">
          {latched ? "Controls are locked while the robot is stopped. Press Resume." : "Paused. Press Resume to continue."}
        </p>
      )}
      <Group title="Movement">
        <Button variant="primary" disabled={locked} onClick={() => run("forward")}><ArrowUp aria-hidden /> Go forward</Button>
        <Button disabled={locked} onClick={() => run("backward")}><ArrowDown aria-hidden /> Go backward</Button>
        <Button disabled={locked} onClick={() => run("rotate_left")}><RotateCcw aria-hidden /> Turn left</Button>
        <Button disabled={locked} onClick={() => run("rotate")}><RotateCw aria-hidden /> Turn right</Button>
        <Button disabled={locked} onClick={() => run("home")}><LocateFixed aria-hidden /> Return to centre</Button>
      </Group>
      <Group title="Start, stop and pause">
        <Button disabled={state !== "idle"} onClick={() => run("start")}><Play aria-hidden /> Start robot</Button>
        <StopButton />
        <Button disabled={latched || state === "idle" || state === "paused"} onClick={() => run("pause")}>
          <Pause aria-hidden /> Pause
        </Button>
        <Button disabled={!latched && state !== "paused"} onClick={resume}><Play aria-hidden /> Resume</Button>
      </Group>
      <Group title="Speed">
        <Button disabled={latched || speed === 1} onClick={() => run("slower")}>Slow down</Button>
        <span className="self-center tabular-nums">Speed {speed} of 3</span>
        <Button disabled={latched || speed === 3} onClick={() => run("faster")}>Speed up</Button>
      </Group>
      <Group title="Emotion">
        {EMOTIONS.map((command) => (
          <Button key={command} disabled={locked} onClick={() => run(command)}>{COMMAND_NAMES[command]}</Button>
        ))}
      </Group>
      <Group title="Functions">
        <Button disabled={locked} onClick={() => run("attention")}>Pay attention</Button>
        <Button disabled={locked} onClick={() => run("confirm")}>Nod yes</Button>
        <Button disabled={latched} aria-pressed={muted} onClick={() => run("mute")}>Mute</Button>
      </Group>
      {!live && (
        <Switch label="Manual override" checked={override} onChange={(value) => manualOverrideStore.set(value)}
          hint="Ignore simulated gesture commands. A stop gesture still stops the robot." />
      )}
    </div>
  );
}

export function Component() {
  const live = useStore(linkStore, isLive);
  return (
    <>
      <p className="border-l-3 border-info py-1 pl-3 text-sm">
        {live ? <><strong>Connected.</strong> These buttons command the robot in the backend.</>
          : <><strong>Simulated controls.</strong> They move the drawing on this screen only.</>}
      </p>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <Panel title="Virtual robot: Joint" aside={<StatusBadge tone="info">{live ? "Virtual" : "Simulated"}</StatusBadge>} flush
          className="lg:sticky lg:top-20">
          <RobotStage />
        </Panel>
        <Panel title="Controls"><Controls live={live} /></Panel>
      </div>
      <Panel title="Command history"><CommandHistory limit={20} /></Panel>
    </>
  );
}
