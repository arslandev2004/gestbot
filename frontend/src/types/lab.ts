/* Mirrors the Testing Lab responses of the backend. null: not measured. */

export type Verdict =
  | "correct" | "incorrect" | "rejected" | "missed" | "invalid" | "passed" | "failed" | "false_command";

export interface LabTrial {
  number: number;
  repetition: number;
  kind: "gesture" | "quiet" | "no_hand" | "two" | "transition" | "observe";
  title: string;
  expected: string[];
  requested_hand: "Left" | "Right" | null;
  status: "valid" | "excluded";
  exclusion_reason: string | null;
  verdict: Verdict;
  predicted: string | null;
  score: number | null;
  frames: number;
  commands: { command: string; accepted: boolean }[];
  command_success: boolean;
  command_latency_ms: number | null;
  stability: number | null;
  fps: number | null;
}

export interface GuidedState {
  phase: "none" | "ready" | "countdown" | "recording" | "confirm" | "finished";
  paused: boolean;
  notice: string | null;
  index: number;
  total: number;
  remaining_s: number | null;
  duration_s: number | null;
  session: { session_id: string; participant: string; purpose: "development" | "evaluation" } | null;
  trial: {
    kind: LabTrial["kind"]; title: string; instruction: string; expected: string[];
    hand: "Left" | "Right" | null; repetition: number;
  } | null;
  results: LabTrial[];
}

export interface Counts {
  trials: number; correct: number; incorrect: number; rejected: number; missed: number; invalid: number;
  accuracy: number | null; rejection_rate: number | null; missed_rate: number | null;
  frames: number; correct_frames: number; rejected_frames: number; missed_frames: number;
  frame_accuracy: number | null;
}

export interface Controller {
  gesture_success: number; gesture_trials: number; success_rate: number | null;
  false_activations: number; false_per_minute: number | null;
}

export interface Spread { median: number | null; p95: number | null }

export interface Summary {
  sessions: number; participants: number; valid_trials: number;
  excluded: Record<string, number>; aborted: number;
  gestures: Counts;
  per_gesture: Record<string, Counts>;
  by_hand: Record<"Left" | "Right", Counts>;
  confusions: { expected: string; predicted: string; trials: number }[];
  stabilized: Controller;
  raw: Controller;
  no_command_minutes: number;
  stability: number | null;
  fps: number | null;
  processing_ms: Spread & { frames: number };
  command_latency_ms: Spread & { commands: number };
  reliability: { title: string; kind: string; verdict: Verdict; expected: string[]; issued: string[]; passed: boolean }[];
}

export interface DatasetRow {
  sample: number;
  expected: string;
  predicted: string | null;
  score: number | null;
  handedness: "Left" | "Right" | null;
  outcome: "correct" | "incorrect" | "rejected" | "missed" | "error";
  detection_ms: number | null;
  points: [number, number][] | null;
}

export interface DatasetState {
  status: "idle" | "running" | "done" | "stopped" | "error";
  done: number;
  total: number;
  partition: "train" | "validation" | null;
  rows: DatasetRow[];
  summary: {
    samples: number; correct: number; incorrect: number; rejected: number; missed: number; error: number;
    accuracy: number | null; accuracy_when_detected: number | null; detection_ms: Spread;
  } | null;
  error: string | null;
}

export interface Verification {
  gesture: string; command: string; times_issued: number; state_before: string; state_after: string;
  changed: string[]; passed: boolean;
}
