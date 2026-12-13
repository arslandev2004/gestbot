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

/* Measured by the backend over the last second. null: nothing to measure. */
export interface Metrics {
  fps: number;
  inference_ms: number | null;
  processing_ms: number | null;
  latency_ms: number | null;
  preview_encode_ms: number | null;
  frames_processed: number;
  frames_skipped: number;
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
}

export interface LastAction {
  command: string;
  source: "gesture" | "button";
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
  source: "user" | "gesture";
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
  | Envelope<"robot.state", RobotStatus>
  | Envelope<"robot.command", RobotCommandEvent>
  | Envelope<"performance.metrics", Metrics>
  | Envelope<"application.error", ApiError>;
