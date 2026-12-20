/* Turns one timed capture into a list of measured findings. It states what was measured and what that is known to
   cost (from scripts/diagnose_live_gap.py on training clips); it never says the user did something wrong. */
import type { DynamicCapture } from "../../types/api";

export interface Finding { level: "problem" | "note" | "ok"; text: string }
const THRESHOLD = 0.647685;
const pct = (v: number) => `${Math.round(v * 100)}%`;

export function diagnose(expected: string, c: DynamicCapture): Finding[] {
  const d = c.diagnostics;
  if (!d) return [];
  const out: Finding[] = [];
  const fps = d.processing_fps;
  if (fps !== null) {
    if (fps < 8) out.push({ level: "problem", text: `Processing speed ${fps} frames/s is below the 8 minimum. The model was trained on 30 frames/s.` });
    else if (fps < 15) out.push({ level: "note", text: `Processing speed ${fps} frames/s (training used 30). On recorded clips, 15 frames/s costs about 4 points of recognition and 7.5 frames/s about 17.` });
    else out.push({ level: "ok", text: `Processing speed ${fps} frames/s is adequate.` });
  }
  if (d.gap_max_ms !== null && d.gap_max_ms > 300) out.push({ level: "note", text: `The longest pause between frames was ${d.gap_max_ms} ms (typical ${d.gap_median_ms} ms).` });
  if (d.hand_share < 0.6) out.push({ level: "problem", text: `A hand was found in only ${pct(d.hand_share)} of ${d.frames} frames (needs 60%).` });
  if (d.hand_frames > 0 && d.hand_span_ms < 700) out.push({ level: "note", text: `The hand was followed for only ${d.hand_span_ms} ms. Training movements last 1.1 to 2.3 s.` });
  if (d.hand_span_ms > 3500) out.push({ level: "note", text: `The hand was followed for ${d.hand_span_ms} ms, longer than any training movement.` });
  if (c.state === "accepted" && c.label === expected) out.push({ level: "ok", text: `Recognised as ${expected} at ${pct(c.confidence ?? 0)}.` });
  else if (c.state === "accepted") out.push({ level: "problem", text: `Recognised as ${c.label}, not ${expected} (${pct(c.confidence ?? 0)}). Model generalisation or direction/orientation is the likely cause.` });
  else if (c.confidence != null) out.push({ level: "problem", text: `Rejected by confidence: ${c.confidence.toFixed(2)} is below ${THRESHOLD.toFixed(2)}${c.closest_label ? `; closest class ${c.closest_label}` : ""}.` });
  else if (c.reason) out.push({ level: "problem", text: `No score: ${c.reason}.` });
  const w = d.whole_sequence;
  if (w) out.push({ level: "note", text: `Whole recording as one window (${w.duration_ms} ms): ${w.label ?? "none"} ${w.confidence != null ? w.confidence.toFixed(2) : ""} ${w.accepted ? "accepted" : "rejected"}.` });
  const hit = d.live_detections.find(([label]) => label === expected);
  if (d.live_detections.length === 0) {
    out.push({ level: c.state === "accepted" && c.label === expected ? "problem" : "note",
      text: c.state === "accepted" && c.label === expected
        ? "The controlled recording was recognised, but automatic live listening saw nothing: the live window search (segmentation) is the weak step."
        : "Automatic live listening also saw nothing." });
  } else if (hit) out.push({ level: "ok", text: `Automatic live listening also recognised ${expected} (${hit[1].toFixed(2)}).` });
  else out.push({ level: "problem", text: `Automatic live listening saw ${d.live_detections.map(([l]) => l).join(", ")} instead.` });
  const side = Object.entries(d.handedness).sort((a, b) => b[1] - a[1])[0]?.[0] ?? "none";
  const dir = d.wrist_dx === null ? "unknown" : d.wrist_dx > 0.03 ? "toward the image right" : d.wrist_dx < -0.03 ? "toward the image left" : "little sideways";
  out.push({ level: "note", text: `Orientation check: hand reported as ${side}; wrist moved ${dir} (camera image, unmirrored; training videos are unmirrored too). Compare with the gesture's direction.` });
  return out;
}
