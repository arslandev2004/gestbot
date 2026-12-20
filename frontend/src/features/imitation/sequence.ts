/* Teach & Replay: a recording is the ordered list of gestures Gestro itself accepted, with when they started and how
   long each lasted. It stores identifiers and times only: no camera footage, no landmarks. It is not training: the
   models never change. Pure and clock-free so it can be tested. */
import type { Category } from "../../lib/recognition/unified";
import type { Shown } from "./live";
import { findEntry } from "./registry";

export interface Step { id: string; name: string; category: Category; source: string; at_ms: number; duration_ms: number; confidence: number | null }
export interface Recording { version: 1; name: string; created: string; steps: Step[] }

export const GAP_CAP_MS = 1200; // a long pause between gestures is replayed as at most this much rest
export const MIN_STEP_MS = 400; // a replayed gesture is shown at least this long

export class Recorder {
  private steps: Step[] = [];
  private open: Step | null = null;
  private origin: number | null = null;

  get recording(): boolean { return this.origin !== null; }
  get timeline(): readonly Step[] { return this.open ? [...this.steps, this.open] : this.steps; }

  start(now: number): void { this.steps = []; this.open = null; this.origin = now; }

  /* Fed with every change the live controller reports. `null` means the humanoid went back to rest. */
  change(shown: Shown | null, now: number): void {
    if (this.origin === null) return;
    this.close(now);
    if (!shown) return;
    const entry = findEntry(shown.id);
    this.open = { id: shown.id, name: entry?.name ?? shown.id, category: shown.source, source: shown.source === "static" ? "Random Forest" : "SVM",
      at_ms: Math.round(now - this.origin), duration_ms: 0, confidence: shown.confidence };
  }

  stop(now: number, name = "Untitled sequence"): Recording {
    this.close(now);
    const steps = this.steps;
    this.origin = null;
    this.open = null;
    this.steps = [];
    return { version: 1, name, created: new Date().toISOString(), steps };
  }

  private close(now: number): void {
    if (!this.open || this.origin === null) return;
    this.open.duration_ms = Math.max(0, Math.round(now - this.origin) - this.open.at_ms);
    if (this.open.duration_ms >= 150) this.steps.push(this.open); // a flicker is not a gesture
    this.open = null;
  }
}

/* What the humanoid should do, and when, to replay a recording. `id: null` is rest. Only gestures that have an
   animation are played; the rest are reported as skipped so nothing is silently dropped. */
export interface Cue { at: number; id: string | null; hold: number }
export function plan(recording: Recording): { cues: Cue[]; skipped: Step[]; total: number } {
  const cues: Cue[] = [], skipped: Step[] = [];
  let clock = 0, previousEnd = 0;
  for (const step of recording.steps) {
    if (!findEntry(step.id)?.animation) { skipped.push(step); continue; }
    const gap = Math.min(GAP_CAP_MS, Math.max(0, step.at_ms - previousEnd));
    if (cues.length && gap > 0) {
      cues.push({ at: clock, id: null, hold: gap });
      clock += gap;
    }
    const hold = Math.max(MIN_STEP_MS, step.duration_ms);
    cues.push({ at: clock, id: step.id, hold });
    clock += hold;
    previousEnd = step.at_ms + step.duration_ms;
  }
  return { cues, skipped, total: clock };
}

const KEY = "gestro.sequences";
export const listSaved = (): Recording[] => {
  try { return (JSON.parse(localStorage.getItem(KEY) ?? "[]") as Recording[]).filter((r) => r?.version === 1 && Array.isArray(r.steps)); } catch { return []; }
};
export function save(recording: Recording): Recording[] {
  const all = [...listSaved().filter((r) => r.created !== recording.created), recording].slice(-20);
  try { localStorage.setItem(KEY, JSON.stringify(all)); } catch { /* storage is optional */ }
  return all;
}
export function remove(created: string): Recording[] {
  const all = listSaved().filter((r) => r.created !== created);
  try { localStorage.setItem(KEY, JSON.stringify(all)); } catch { /* storage is optional */ }
  return all;
}
export function parse(text: string): Recording | null {
  try {
    const r = JSON.parse(text) as Recording;
    return r?.version === 1 && Array.isArray(r.steps) && r.steps.every((s) => typeof s.id === "string" && Number.isFinite(s.at_ms) && Number.isFinite(s.duration_ms)) ? r : null;
  } catch { return null; }
}
