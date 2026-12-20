import { COMMAND_NAMES, type RobotCommand } from "../gestures";
import { SCHEMA_VERSION, type ServerEvent } from "../../types/api";
import {
  addCapped, aslStore, commandStore, decisionStore, dynamicStore, metricsStore, modelStore, predictionHistoryStore, predictionStore, robotStore,
  systemStore,
} from "../stores/stores";

/* Turns server events into store updates. Both the simulator and the real
   backend feed this. Old, unknown or newer-version messages are ignored. */
export function createEventApplier(options: { onlyChanges?: boolean } = {}): (event: ServerEvent) => void {
  const latest = new Map<string, number>();
  let lastSeen = ""; // a camera repeats the same result many times a second
  return (event) => {
    if (event.schema_version !== SCHEMA_VERSION) return;
    if (event.sequence <= (latest.get(event.type) ?? -1)) return;
    latest.set(event.type, event.sequence);
    switch (event.type) {
      case "robot.state":
        robotStore.set(event.payload);
        break;
      case "recognition.prediction": {
        predictionStore.set(event.payload.predictions);
        decisionStore.set(event.payload.decision ?? null);
        const classified = event.payload.predictions.filter((p) => p.label !== null);
        const seen = classified.map((p) => `${p.status}:${p.label}:${p.handedness}`).join();
        const repeated = options.onlyChanges === true && seen === lastSeen;
        lastSeen = seen;
        if (classified.length > 0 && !repeated) {
          predictionHistoryStore.set((history) => addCapped(history, ...classified));
        }
        break;
      }
      case "recognition.asl":
        aslStore.set(event.payload);
        break;
      case "recognition.dynamic":
        dynamicStore.set(event.payload);
        break;
      case "system.status":
        systemStore.set(event.payload);
        if (event.payload.session.state !== "running") {
          predictionStore.set([]); // never leave an old result on screen
          decisionStore.reset();
          metricsStore.set(null);
          dynamicStore.set(null);
          lastSeen = "";
        }
        break;
      case "performance.metrics":
        metricsStore.set(event.payload);
        break;
      case "robot.command": {
        const { command, source, gesture } = event.payload;
        commandStore.set((list) => addCapped(list, {
          id: event.event_id, time: event.timestamp,
          title: COMMAND_NAMES[command as RobotCommand] ?? "Resume",
          detail: source === "gesture" ? `gesture: ${gesture}` : "button",
        }));
        break;
      }
      case "model.status":
        modelStore.set(event.payload);
        break;
      default:
        break;
    }
  };
}
