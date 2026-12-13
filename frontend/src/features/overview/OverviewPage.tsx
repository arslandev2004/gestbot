import { FlaskConical, Video } from "lucide-react";
import { CommandHistory } from "../../components/history/CommandHistory";
import { useRobotPose } from "../../components/robot/useRobotPose";
import { ButtonLink } from "../../components/ui/Button";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import { MODEL } from "../../lib/model";
import { THRESHOLD } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, predictionHistoryStore, systemStore } from "../../lib/stores/stores";
import { CAMERA_STATUS } from "../studio/Live";

function Activity() {
  const live = useStore(linkStore, isLive);
  const history = useStore(predictionHistoryStore);
  const accepted = history.filter((p) => p.accepted).length;
  return (
    <Facts items={[
      [live ? "Changes seen" : "Simulated predictions", history.length],
      ["Accepted", accepted],
      ["Below threshold", history.length - accepted],
      ["Live recognition", live ? "Connected" : "Connect in Live Studio"],
    ]} />
  );
}

export function Component() {
  const system = useStore(systemStore);
  const robot = useRobotPose();
  const live = useStore(linkStore, isLive);
  const [cameraTone, camera] = live ? CAMERA_STATUS[system?.session.state ?? "off"] : ["off" as const, "Not connected"];
  const status: [string, Tone, string][] = [
    ["Application", "ok", "Interface running"],
    ["Backend", live ? "ok" : "off", live ? "Connected" : "Not connected"],
    ["Model", system?.model === "loaded" ? "ok" : "off",
      !system ? "Not checked (backend not connected)" : system.model === "loaded" ? "Loaded and verified" : "Not available"],
    ["Camera", cameraTone, camera],
    ["Robot", robot.pose === "stopped" ? "error" : "info", live ? robot.words : `${robot.words} (simulated)`],
  ];
  return (
    <>
      <div className="grid gap-3">
        <h2>Control a virtual robot with your hand</h2>
        <p className="text-muted">
          Connect the local backend in Live Studio to use your camera, or try the screens in simulation mode.
        </p>
        <div className="flex flex-wrap gap-2">
          <ButtonLink to="/studio" variant="primary"><Video aria-hidden /> Open Live Studio</ButtonLink>
          <ButtonLink to="/lab"><FlaskConical aria-hidden /> Open Testing Lab</ButtonLink>
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Status">
          <ul className="grid gap-2">
            {status.map(([name, tone, text]) => (
              <li key={name} className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-2">
                <span className="font-medium">{name}</span>
                <StatusBadge tone={tone}>{text}</StatusBadge>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel title="Model" aside={<span className="text-sm text-muted">documented, not live</span>}>
          <Facts items={[
            ["Type", `${MODEL.algorithm}, ${MODEL.trees} trees`],
            ["Version", `${MODEL.name} ${MODEL.version}`],
            ["Labels", `${MODEL.classCount} (18 gestures and no_gesture)`],
            ["Accepts from", `score ${THRESHOLD.toFixed(2)}`],
          ]} />
        </Panel>
        <Panel title="Recognition activity"><Activity /></Panel>
        <Panel title="Recent activity">
          <CommandHistory limit={5} action={<ButtonLink to="/studio">Try a gesture</ButtonLink>} />
        </Panel>
      </div>
      <Panel title="Getting started">
        <ol className="list-decimal pl-5">
          <li>Learn a few gestures in the Gesture Guide.</li>
          <li>Open Live Studio, paste the access token and start the camera.</li>
          <li>Show a gesture. Show Stop to stop the robot, then press Resume.</li>
        </ol>
      </Panel>
    </>
  );
}
