/* One shape for every recogniser. Gestro has three sources: the Random Forest (static poses), the SVM (movements) and,
   once validated, the pretrained ASL model. The geometric pointing rule is deliberately not a model and is only
   labelled as such. Nothing here decides what to do with a recognition: it only describes it. */
import type { AslResult, DynamicRecognition, Prediction } from "../../types/api";

export type Category = "static" | "dynamic" | "asl" | "pointing";
export type RecognitionStatus = "recognized" | "uncertain" | "unsupported" | "no_hand";

export interface RecognitionEvent {
  id: string;                    // the model's own identifier: "fist", "class_03", "hello"
  name: string;                  // human-readable
  category: Category;
  source: string;                // which model produced it
  confidence: number | null;     // the model's score for its choice: NOT how correct the user's gesture was
  status: RecognitionStatus;
  timestamp: number;             // performance.now() when this page received it
  latency_ms: number | null;     // camera frame to result, as measured by the backend, when known
  hand?: "Left" | "Right" | null;
}

export const SOURCES: Record<Category, string> = {
  static: "Random Forest (static poses)",
  dynamic: "SVM dyn-v1 (movements)",
  asl: "Pretrained ASL model (250 signs)",
  pointing: "Geometric rule (not a model)",
};

export function fromStatic(p: Prediction, name: string, now: number, latency: number | null): RecognitionEvent {
  const status: RecognitionStatus = p.status === "recognized" ? "recognized" : p.status === "uncertain" ? "uncertain"
    : p.status === "no_hand" || p.status === "not_detected" ? "no_hand" : "uncertain";
  return { id: p.label ?? "", name, category: "static", source: SOURCES.static, confidence: p.score, status, timestamp: now,
    latency_ms: latency, hand: p.handedness };
}

export function fromDynamic(d: DynamicRecognition, name: string, now: number, latency: number | null): RecognitionEvent {
  const status: RecognitionStatus = d.state === "accepted" ? "recognized" : d.state === "low_confidence" ? "uncertain" : "no_hand";
  return { id: d.label ?? "", name, category: "dynamic", source: SOURCES.dynamic, confidence: d.confidence ?? null, status, timestamp: now,
    latency_ms: latency };
}

/* An accepted ASL word. A rejected attempt is not a recognition and gives no event. */
export function fromAsl(r: AslResult, name: string, now: number): RecognitionEvent | null {
  if (r.status !== "accepted" || r.id === null) return null;
  return { id: r.id, name, category: "asl", source: SOURCES.asl, confidence: r.confidence, status: "recognized",
    timestamp: now, latency_ms: r.latency_ms ?? null, hand: null };
}
