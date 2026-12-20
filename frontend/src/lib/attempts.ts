/* Scoring one test attempt, and the CSV of attempts. Pure functions: no store, no clock. */
import type { DynamicRecognition, Prediction } from "../types/api";

export type DynamicResult = Pick<DynamicRecognition, "state" | "label" | "confidence"> & { reason?: string | null; closest_label?: string | null; closest_confidence?: number | null };

export type TestModel = "static_e8" | "dynamic_svm";
export type Outcome = "correct" | "incorrect" | "rejected" | "no_result";

export interface Judgement {
  predicted: string | null;
  confidence: number | null;
  outcome: Outcome;
  status: string;
  detail: string;
}

export interface Attempt extends Judgement {
  id: number;
  time: string; // ISO time the attempt ended
  model: TestModel;
  expected: string;
  seconds: number; // from the start of listening to the result
  /* What the opt-in test gate did with it (robot interaction test only). */
  command?: { executed: boolean; action: string | null; reason: string };
}

/* Static: `frames` are the predictions that arrived while listening (one list per frame, one entry per hand).
   The answer is the label most frames agreed on among ACCEPTED frames; below-threshold frames are rejections. */
export function judgeStatic(expected: string, frames: Prediction[][]): Judgement {
  const all = frames.flat();
  const accepted = all.filter((p) => p.accepted && p.label !== null);
  if (accepted.length === 0) {
    const unsure = all.filter((p) => p.status === "uncertain" && p.label !== null);
    if (unsure.length > 0) {
      const best = unsure.reduce((a, b) => ((b.score ?? 0) > (a.score ?? 0) ? b : a));
      return { predicted: null, confidence: best.score, outcome: "rejected", status: "uncertain",
        detail: `${unsure.length} frames below the threshold (best guess ${best.label}, not accepted)` };
    }
    return { predicted: null, confidence: null, outcome: "no_result", status: "no_hand",
      detail: all.length === 0 ? "no predictions arrived" : "no hand was classified" };
  }
  const votes = new Map<string, Prediction[]>();
  accepted.forEach((p) => votes.set(p.label as string, [...(votes.get(p.label as string) ?? []), p]));
  const top = [...votes.entries()].sort((a, b) => b[1].length - a[1].length)[0];
  if (!top) return { predicted: null, confidence: null, outcome: "no_result", status: "no_hand", detail: "no hand was classified" };
  const [label, mine] = top;
  const scores = mine.map((p) => p.score).filter((x): x is number => typeof x === "number");
  const confidence = scores.length ? scores.reduce((a, b) => a + b, 0) / scores.length : null;
  return { predicted: label, confidence, outcome: label === expected ? "correct" : "incorrect", status: "recognized",
    detail: `${mine.length} of ${accepted.length} accepted frames said ${label}` };
}

/* Dynamic: `result` is the first classification that finished AFTER the attempt began; null means none came in time. */
export function judgeDynamic(expected: string, result: DynamicResult | null): Judgement {
  if (result === null) {
    return { predicted: null, confidence: null, outcome: "no_result", status: "timeout",
      detail: "no movement was classified in time" };
  }
  if (result.state === "accepted" && result.label) {
    return { predicted: result.label, confidence: result.confidence, outcome: result.label === expected ? "correct" : "incorrect",
      status: "accepted", detail: "accepted at or above the model's threshold" };
  }
  const reasons: Record<string, string> = {
    low_confidence: "best confidence below the threshold: no class given",
    insufficient_data: "the hand was missing from too many frames",
    no_gesture: "the model chose no gesture", error: "the model could not classify",
    unavailable: "the dynamic model is not available",
  };
  return { predicted: null, confidence: result.confidence, outcome: result.state === "error" || result.state === "unavailable" ? "no_result" : "rejected",
    status: result.state,
    detail: `${result.reason ?? reasons[result.state] ?? result.state}${result.closest_label ? `; closest class ${result.closest_label} at ${Math.round((result.closest_confidence ?? 0) * 100)}%, not accepted` : ""}` };
}

export const CSV_COLUMNS = ["attempt", "time", "model", "expected", "predicted", "confidence", "outcome", "status", "detail", "seconds"] as const;

const cell = (value: unknown) => {
  let text = value === null || value === undefined ? "" : String(value);
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`; // a spreadsheet must never run a cell as a formula
  return /[",\n\r]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
};

export function attemptsToCsv(attempts: readonly Attempt[]): string {
  const rows = attempts.map((a) => [a.id, a.time, a.model, a.expected, a.predicted, a.confidence === null ? "" : a.confidence.toFixed(4),
    a.outcome, a.status, a.detail, a.seconds.toFixed(2)]);
  return [CSV_COLUMNS.join(","), ...rows.map((r) => r.map(cell).join(","))].join("\r\n") + "\r\n";
}

export function tally(attempts: readonly Attempt[]) {
  const count = (o: Outcome) => attempts.filter((a) => a.outcome === o).length;
  return { total: attempts.length, correct: count("correct"), incorrect: count("incorrect"),
    rejected: count("rejected"), noResult: count("no_result") };
}
