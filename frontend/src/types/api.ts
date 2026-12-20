/* Mirrors backend/app/schemas. Field names stay in snake_case, as sent on the wire. */

export type ModelStatus = "not_loaded" | "loaded" | "unavailable" | "verification_failed";
export type CameraStatus = "not_initialized" | "initialized" | "unavailable";
export type RobotState =
  | "idle" | "active" | "moving" | "rotating" | "happy" | "disappointed" | "celebrating" | "dancing"
  | "attention" | "greeting" | "paused" | "stopped" | "disconnected";

export type Heading = "up" | "right" | "down" | "left";

export interface SystemStatus {
  application: string;
  backend_ready: boolean;
  model: ModelStatus;
  camera: CameraStatus;
  recognition: "inactive" | "active";
  robot: RobotState;
  sandbox: "not_checked" | "available" | "unavailable" | "unsupported_platform";
  version: string;
  session: SessionStatus;
}

export interface SessionStatus {
  state: "off" | "starting" | "running" | "stopping" | "error";
  stage: "sandbox" | "camera" | null;
  error: { code: string; message: string } | null;
  width: number | null;
  height: number | null;
}

/* Dynamic gesture recognition in shadow mode: shown, never acted on. Classes are dataset
   numbers (class_01..class_27); no class has a verified name or a robot command. */
export type DynamicState =
  | "unavailable" | "loading" | "idle" | "collecting" | "accepted" | "low_confidence" | "no_gesture"
  | "insufficient_data" | "error";

/* The pretrained ASL engine (its own sandboxed Holistic worker). Only active in the ASL context. */
export interface AslResult {
  status: "accepted" | "rejected"; reason: string | null; id: string | null; confidence: number | null;
  top: { id: string; confidence: number }[]; duration_ms: number; frames: number; inference_ms: number | null;
  latency_ms?: number; threshold: number;
}
export interface AslRuntime {
  active: boolean; state: "off" | "starting" | "ready" | "error"; phase?: "waiting" | "signing" | "deciding"; error: string | null; hand_gestures_paused: boolean;
  threshold: number; last: AslResult | null; segments: number; accepted: number; rejected_low_confidence: number;
  rejected_too_short: number; processing_fps: number | null; extract_ms: number | null; inference_ms: number | null;
  max_frame_gap_ms: number | null;
}

export interface DynamicRecognition {
  shadow: true;
  command_enabled: false;
  model: "not_loaded" | "loading" | "loaded" | "unavailable";
  route: "static" | "dynamic" | "stop" | "none";
  route_reason: string | null;
  movement: string | null;
  state: DynamicState;
  class_id: number | null;
  label: string | null;
  confidence: number | null;
  threshold: number | null;
  age_s: number | null;
  would_mask_static: boolean;
  live_listening?: boolean;
  result_seq?: number;
  coach?: { code: string; message: string; guess?: string; confidence?: number } | null; // advice when a movement was not recognised
  capture_quality?: { fps: number | null; ok: boolean | null }; // frames per second the models really receive
  segments: number;
  accepted: number;
  /* A timed capture asked for by the Model test: classified once, without the movement gate. */
  capture?: DynamicCapture | null;
  interaction?: Interaction | null;
}

/* How recognised gestures drive the delivery mission (backend/app/services/hybrid_control.py). */
export interface Interaction {
  mode: "standard" | "mission";
  sources: "hybrid" | "static" | "dynamic";
  dynamic: boolean;
  swap_directions: boolean;
  direction_space: string;
  executed: number;
  static_overrides: Record<string, string>;
  dynamic_map: Record<string, string>;
  dynamic_status: string;
  threshold: number;
  last: { seq: number; accepted: boolean; reason: string; class_id: number | null; confidence: number | null; action: string | null; name: string | null } | null;
}

export interface DynamicCapture {
  id: number;
  phase: "recording" | "classifying" | "done";
  seconds: number;
  state?: DynamicState;
  label?: string | null;
  class_id?: number | null;
  confidence?: number | null;
  reason?: string | null;
  frames?: number;
  hand_frames?: number;
  window_ms?: number | null;
  /* The model's nearest class even when it was not accepted (test page only; never a result). */
  closest_label?: string | null;
  closest_confidence?: number | null;
  /* What the recording looked like to the model (measured; for finding out why a test failed). */
  diagnostics?: {
    processing_fps: number | null; frames: number; hand_frames: number; hand_share: number; hand_span_ms: number;
    gap_median_ms: number | null; gap_max_ms: number | null; handedness: Record<string, number>; wrist_dx: number | null;
    whole_sequence: { label: string | null; confidence: number | null; accepted: boolean; reason: string | null; duration_ms: number } | null;
    live_detections: [string, number][];
  };
  /* What the opt-in test gate did with this result (dynamic commands are off by default). */
  command?: { executed: boolean; action: string | null; reason: string };
}

/* Measured by the backend over the last second. null: nothing to measure. */
export interface Metrics {
  fps: number;
  inference_ms: number | null;
  processing_ms: number | null;
  latency_ms: number | null;
  preview_encode_ms: number | null;
  detect_ms?: number | null;
  recognition_ms?: number | null;
  frames_processed: number;
  frames_skipped: number;
  /* Measured over the same one-second window; absent from older backends. */
  camera_fps?: number | null;
  dropped_percent?: number | null;
}

export interface ModelInfo {
  status: ModelStatus;
  verification: "not_verified" | "verified" | "failed";
  name: string | null;
  version: string | null;
  trees: number | null;
  input_features: number | null;
  class_count: number | null;
  classes: string[] | null;
  threshold: number | null;
  score_meaning: string;
}

export type RecognitionState =
  | "recognized" | "uncertain" | "no_gesture" | "no_hand" | "not_detected" | "error";

export type RejectionReason =
  | "below_threshold" | "invalid_landmarks" | "no_hand" | "detector_failed" | "recognition_failed";

export interface Prediction {
  prediction_id: string;
  timestamp: string;
  status: RecognitionState;
  label: string | null;
  score: number | null;
  handedness: "Left" | "Right" | null;
  hand_id: number | null;
  accepted: boolean;
  rejection_reason: RejectionReason | null;
  finger_angle?: number | null; // geometric pointing rule, not a model output
  finger_direction?: "up" | "down" | "left" | "right" | null;
}

export interface RobotStatus {
  state: RobotState;
  latched: boolean;
  reason: string;
  revision: number;
  updated_at: string;
  action: string | null;
  speed: 1 | 2 | 3;
  muted: boolean;
  position: { x: number; y: number };
  heading: Heading;
  last_action: LastAction | null;
  mission?: MissionStatus | null;
}

export type MissionState = "ready" | "navigate_to_pickup" | "package_collected" | "transporting" | "delivery_completed";
export interface MissionEvent { kind: "pickup" | "deliver" | "blocked" | "stopped" | "reset" | "destination" | "return"; ok: boolean; message: string; seq: number }
export interface MissionStatus {
  state: MissionState;
  package: "at_pickup" | "on_robot" | "delivered";
  objective: string;
  commands: number;
  blocked: number;
  started_at: string | null;
  finished_at: string | null;
  elapsed_s: number | null;
  can_pickup: boolean;
  can_deliver: boolean;
  can_return?: boolean; // not carrying the package, not at the depot, and a clear route exists
  returning?: boolean; // driving back to the depot by itself
  depot?: { x: number; y: number };
  pickup: { x: number; y: number };
  delivery: { x: number; y: number };
  pickup_radius: number;
  grid: number;
  obstacles: { x: number; y: number }[];
  last_event: MissionEvent | null;
  destination?: number;
  houses?: { number: number; x: number; y: number }[];
}

export interface LastAction {
  command: string;
  source: "gesture" | "button" | "dynamic_gesture";
  gesture: string | null;
  accepted: boolean;
  message: string;
  at: string;
}

/* What the backend made of the latest frame. */
export interface Decision {
  kind: "stop" | "holding" | "executed" | "refused" | "held" | "conflict" | "unmapped" | "uncertain" | "neutral";
  message: string;
  command: string | null;
  gesture: string | null;
}

export interface RobotCommandResult extends RobotStatus {
  changed: boolean;
}

export interface RobotCommandEvent {
  command: string;
  source: "user" | "gesture" | "dynamic_gesture";
  gesture?: string;
  prediction_id?: string;
}

export interface ApiError {
  code: string;
  message: string;
  timestamp?: string;
  details?: Record<string, unknown> | null;
}

export const SCHEMA_VERSION = 1;

interface Envelope<Type extends string, Payload> {
  event_id: string;
  type: Type;
  timestamp: string;
  schema_version: number;
  sequence: number;
  payload: Payload;
}

export type ServerEvent =
  | Envelope<"system.status", SystemStatus>
  | Envelope<"model.status", ModelInfo>
  | Envelope<"recognition.prediction", { predictions: Prediction[]; decision?: Decision | null }>
  | Envelope<"recognition.dynamic", DynamicRecognition>
  | Envelope<"recognition.asl", AslRuntime>
  | Envelope<"robot.state", RobotStatus>
  | Envelope<"robot.command", RobotCommandEvent>
  | Envelope<"performance.metrics", Metrics>
  | Envelope<"application.error", ApiError>;
