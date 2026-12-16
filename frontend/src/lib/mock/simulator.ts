/* Simulation mode. Produces the same event envelopes as the backend, from the
   same rules. No camera, no MediaPipe and no model are involved. Each simulated
   gesture is one deliberate input, so there is no hold time or cooldown here. */
import type { Decision, Prediction, RobotCommandResult, RobotStatus, ServerEvent } from "../../types/api";
import { COMMAND_NAMES, findGesture, SAFETY_STOP, THRESHOLD, type RobotCommand } from "../gestures";
import { createEventApplier } from "../realtime/applyEvent";
import type { GestroClient } from "../realtime/client";
import {
  addCapped, commandStore, decisionStore, interpretationStore, manualOverrideStore, predictionStore,
  robotStore, sessionStore,
} from "../stores/stores";
import { apply, IDLE_AFTER_MS, isEngaged } from "./robotMachine";

export interface SimulatedHand {
  label: string;
  score: number;
  handedness: "Left" | "Right";
}

/* null: a frame with no hand in it. */
export function makePrediction(hand: SimulatedHand | null, id: string, handId: number): Prediction {
  const base = { prediction_id: id, timestamp: new Date().toISOString() };
  if (hand === null) {
    return { ...base, status: "no_hand", label: null, score: null, handedness: null,
      hand_id: null, accepted: false, rejection_reason: "no_hand" };
  }
  const uncertain = hand.score < THRESHOLD;
  return {
    ...base, hand_id: handId,
    status: uncertain ? "uncertain" : hand.label === "no_gesture" ? "no_gesture" : "recognized",
    label: hand.label, score: hand.score, handedness: hand.handedness,
    accepted: !uncertain, rejection_reason: uncertain ? "below_threshold" : null,
  };
}

export class Simulator implements GestroClient {
  readonly mode = "simulation";
  private listeners = new Set<(event: ServerEvent) => void>([createEventApplier()]);
  private sequence = 0;
  private ids = 0;
  private actionTimer: ReturnType<typeof setTimeout> | undefined;
  private idleTimer: ReturnType<typeof setTimeout> | undefined;
  private paused: Partial<RobotStatus> = {}; // what Resume goes back to
  private pausedFor = 0;
  private endsAt = 0;

  subscribe(listener: (event: ServerEvent) => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  private emit(type: ServerEvent["type"], payload: ServerEvent["payload"]): void {
    this.sequence += 1;
    const event = { event_id: `sim-${this.sequence}`, type, timestamp: new Date().toISOString(),
      schema_version: 1, sequence: this.sequence, payload } as ServerEvent;
    this.listeners.forEach((listener) => listener(event));
  }

  private log(title: string, detail: string): void {
    this.ids += 1;
    const entry = { id: `log-${this.ids}`, time: new Date().toISOString(), title, detail };
    commandStore.set((list) => addCapped(list, entry));
  }

  private update(change: Partial<RobotStatus>, reason: string): void {
    const current = robotStore.get();
    const state = change.state ?? current.state;
    this.emit("robot.state", {
      ...current, ...change, state, latched: state === "stopped" || state === "disconnected",
      reason, revision: current.revision + 1, updated_at: new Date().toISOString(),
    });
  }

  /* Ends the current action after `duration`, then waits to go idle. */
  private schedule(duration: number): void {
    this.clearTimers();
    const waitForIdle = () => {
      this.idleTimer = setTimeout(() => {
        const { state } = robotStore.get();
        if (isEngaged(state) && state !== "paused") {
          this.update({ state: "idle", action: null }, "no_gesture_timeout");
        }
      }, IDLE_AFTER_MS);
    };
    if (!duration) {
      waitForIdle();
      return;
    }
    this.endsAt = Date.now() + duration;
    this.actionTimer = setTimeout(() => {
      this.endsAt = 0;
      this.update({ state: "active", action: null }, "action_finished");
      waitForIdle();
    }, duration);
  }

  private clearTimers(): void {
    clearTimeout(this.actionTimer);
    clearTimeout(this.idleTimer);
    this.endsAt = 0;
  }

  private pause(reason: string): boolean {
    const current = robotStore.get();
    if (!isEngaged(current.state) || current.state === "paused") return false;
    this.paused = { state: current.state, action: current.action };
    const left = this.endsAt ? Math.max(0, this.endsAt - Date.now()) : 0;
    this.clearTimers();
    this.pausedFor = left;
    this.update({ state: "paused" }, reason);
    return true;
  }

  private unpause(reason: string): void {
    this.update(this.paused, reason);
    this.schedule(this.pausedFor);
  }

  async stopRobot(source = "Stop button"): Promise<RobotCommandResult> {
    this.clearTimers(); // stop first, with no delay
    const { state, reason } = robotStore.get();
    const changed = state !== "stopped";
    // The button was pressed too: gestures no longer release this stop.
    if (!changed && reason.startsWith("gesture:") && !source.startsWith("gesture:")) {
      this.update({}, source);
    }
    if (changed) {
      this.update({ state: "stopped", action: null }, source);
      this.log("Stop", source);
    }
    return { ...robotStore.get(), changed };
  }

  /* The on-screen Resume button. */
  async resumeRobot(): Promise<RobotCommandResult> {
    const { latched, state } = robotStore.get();
    const changed = latched || state === "paused";
    if (latched) this.update({ state: "idle", action: null }, "resume_button");
    else if (changed) this.unpause("resume_button");
    if (changed) this.log("Resume", "Resume button");
    return { ...robotStore.get(), changed };
  }

  /* Applies one command to the simulated robot and says what happened. */
  command(command: RobotCommand, source: string, gesture: string | null = null): string {
    let done: boolean;
    let message: string;
    let status = robotStore.get();
    // As in the backend: the next command gesture releases a stop made by a gesture.
    const released = command !== "stop" && status.state === "stopped"
      && status.reason.startsWith("gesture:") && source.startsWith("gesture:");
    if (released) {
      this.update({ state: "idle", action: null }, source);
      status = robotStore.get();
    }
    if (command === "stop") {
      void this.stopRobot(source);
      [done, message] = [true, source.startsWith("gesture:")
        ? "Stopped. Show another gesture to continue." : "Stopped. Only the Resume button releases it."];
    } else if (released && (command === "pause" || command === "resume_pause")) {
      [done, message] = [true, "Released"];
    } else if (command === "pause") {
      done = this.pause(source);
      message = done ? "Paused" : "Pause ignored: there is nothing to pause";
    } else if (command === "resume_pause") {
      done = status.state === "paused";
      if (done) this.unpause(source);
      message = done ? "Continuing" : status.latched
        ? "Continue ignored: the robot is stopped. Press Resume robot."
        : "Continue ignored: the robot is not paused";
    } else {
      const outcome = apply(status, command);
      ({ done, message } = outcome);
      if (done) {
        this.update(outcome.change, source);
        if (outcome.duration) this.schedule(outcome.duration);
        else if (command === "start") this.schedule(0);
      }
    }
    this.update({ last_action: { command, gesture, source: gesture ? "gesture" : "button",
      accepted: done, message, at: new Date().toISOString() } }, robotStore.get().reason);
    if (done && command !== "stop") this.log(COMMAND_NAMES[command], source);
    return message;
  }

  startSession(): void {
    sessionStore.set("running");
    interpretationStore.set("Choose a gesture to simulate.");
  }

  pauseSession(): void {
    sessionStore.set("paused");
    this.pause("session_paused");
    interpretationStore.set("Simulation paused.");
  }

  stopSession(): void {
    sessionStore.set("off");
    this.pause("session_stopped"); // nothing keeps moving unattended
    predictionStore.set([]);
    decisionStore.reset();
    interpretationStore.set("");
  }

  /* One simulated frame with zero, one or two hands. */
  showHands(hands: SimulatedHand[]): void {
    if (sessionStore.get() !== "running") return;
    const predictions = (hands.length ? hands : [null]).map((hand, index) => {
      this.ids += 1;
      return makePrediction(hand, `sim-p${this.ids}`, index);
    });
    // As in the backend: act first (a stop needs no confirmation), then publish.
    const decision = this.decide(predictions);
    interpretationStore.set(decision.kind === "executed" || decision.kind === "stop"
      ? COMMAND_NAMES[decision.command as RobotCommand] : decision.message);
    this.emit("recognition.prediction", { predictions, decision });
  }

  private decide(predictions: Prediction[]): Decision {
    const none = (kind: Decision["kind"], message: string): Decision =>
      ({ kind, message, command: null, gesture: null });
    const recognised = predictions.filter((p) => p.status === "recognized");
    const stop = recognised.find((p) => p.label !== null && SAFETY_STOP.has(p.label));
    if (stop?.label) {
      this.command("stop", `gesture: ${stop.label}`, stop.label);
      return { kind: "stop", command: "stop", gesture: stop.label,
        message: `${findGesture(stop.label)?.name}: emergency stop` };
    }
    const commands = new Set(recognised.flatMap((p) => findGesture(p.label)?.command ?? []));
    if (commands.size > 1) return none("conflict", "Two hands show different commands. No action.");
    const [command] = commands;
    if (!command) {
      const shown = recognised[0];
      if (shown) return none("unmapped", `${findGesture(shown.label)?.name} has no action`);
      if (predictions.some((p) => p.status === "uncertain")) {
        return none("uncertain", `Uncertain: the score is below ${THRESHOLD.toFixed(2)}`);
      }
      return none("neutral", predictions.some((p) => p.status === "no_hand")
        ? "No hand in view" : "No command gesture");
    }
    const label = recognised.find((p) => findGesture(p.label)?.command === command)?.label ?? "";
    if (manualOverrideStore.get() && command !== "stop") {
      return none("refused", "Ignored: manual override is on");
    }
    const message = this.command(command, `gesture: ${label}`, label);
    const accepted = robotStore.get().last_action?.accepted === true;
    return { kind: accepted ? "executed" : "refused", command, gesture: label, message };
  }
}

export const simulator = new Simulator();
