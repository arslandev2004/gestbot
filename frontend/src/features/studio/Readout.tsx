import { useRobotPose } from "../../components/robot/useRobotPose";
import { ScoreMeter } from "../../components/prediction/ScoreMeter";
import { COMMAND_NAMES, gestureName, type RobotCommand } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import {
  decisionStore, interpretationStore, isLive, linkStore, predictionStore, robotStore, systemStore,
} from "../../lib/stores/stores";
import type { Prediction } from "../../types/api";

const STATUS: Record<Prediction["status"], string> = {
  recognized: "Recognised", uncertain: "Uncertain", no_gesture: "No gesture",
  no_hand: "No hand", not_detected: "Detection failed", error: "Could not classify",
};

function Row({ prediction }: { prediction: Prediction | undefined }) {
  return (
    <div className="grid grid-cols-2 items-end gap-3 md:grid-cols-[1.2fr_1.6fr_0.7fr]">
      <div>
        <p className="text-xs text-muted">Gesture{prediction && ` · ${STATUS[prediction.status]}`}</p>
        <p className="text-2xl font-semibold break-words" data-testid="gesture">{gestureName(prediction?.label)}</p>
      </div>
      <div className="max-md:order-last max-md:col-span-2">
        <p className="text-xs text-muted">Confidence (share of tree votes, not a probability)</p>
        <ScoreMeter score={prediction?.score ?? null} />
      </div>
      <div>
        <p className="text-xs text-muted">Hand</p>
        <p className="text-lg">{prediction?.handedness ?? "—"}</p>
      </div>
    </div>
  );
}

/* What was seen, what it meant, what the robot did and why. */
export function Readout() {
  const predictions = useStore(predictionStore);
  const simulated = useStore(interpretationStore);
  const decision = useStore(decisionStore);
  const live = useStore(linkStore, isLive);
  const running = useStore(systemStore, (s) => s?.session.state === "running");
  const lastAction = useStore(robotStore, (r) => r.last_action);
  const { words } = useRobotPose();
  const [first, second] = predictions;
  const recognised = decision?.command ? COMMAND_NAMES[decision.command as RobotCommand] : "None";
  const command = live ? (running ? recognised : "Start the camera to begin")
    : simulated || "Start the simulation to begin";
  return (
    <section aria-label="Current prediction" className="grid gap-3 border-y border-line py-4">
      <Row prediction={first} />
      {second && <Row prediction={second} />}
      <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
        {([
          ["Recognised command", command, "command"],
          ["Recognition status", decision?.message ?? "Waiting", "status"],
          ["Robot state", words, "readout-state"],
          ["Last action", lastAction?.message ?? "None yet", "last-action"],
        ] as const).map(([term, value, id]) => (
          <div key={id}>
            <dt className="text-xs text-muted">{term}</dt>
            <dd className="font-semibold break-words" data-testid={id}>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
