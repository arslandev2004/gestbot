/* What Gestro is doing right now, drawn on the camera picture: get ready, perform, cooldown, and what you just performed. */
import { useEffect, useState } from "react";
import { gestureName, useCatalogue, type GestureCatalogue } from "../../lib/catalogue";
import { recordUiStore } from "../../lib/liveView";
import { createStore, useStore } from "../../lib/stores/createStore";
import { aslStore, dynamicStore } from "../../lib/stores/stores";
import type { AslRuntime, DynamicRecognition } from "../../types/api";
import { describeCapture } from "./DynamicRecord";

export const RESULT_SHOW_MS = 4000;
export const COOLDOWN_MS = 2000; // the backend ignores the same movement for 2 s after a live result

export interface Reported { key: string; kind: "live" | "capture"; at: number; label: string | null; confidence: number | null; text: string; accepted: boolean }
export const reportedStore = createStore<Reported | null>(null);

export interface Overlay { tone: "info" | "ok" | "warning"; title: string; detail: string; chip?: string }

/* Pure: what to show at time `now`. */
export function deriveOverlay(d: DynamicRecognition | null, count: number | null, reported: Reported | null, now: number): Overlay | null {
  if (!d || d.model !== "loaded") return null;
  if (count !== null) return { tone: "info", title: "Get ready", detail: String(count) };
  const c = d.capture;
  if (c?.phase === "recording") return { tone: "warning", title: "Perform the gesture now", detail: "Recording…" };
  if (c?.phase === "classifying") return { tone: "info", title: "Working out the result…", detail: "" };
  if (reported && now - reported.at < RESULT_SHOW_MS) {
    const cooling = reported.kind === "live" && reported.accepted && now - reported.at < COOLDOWN_MS;
    return reported.accepted
      ? { tone: "ok", title: "You performed", detail: `${reported.text}${reported.confidence !== null ? ` · ${Math.round(reported.confidence * 100)}%` : ""}`, chip: cooling ? "Cooldown" : undefined }
      : { tone: "warning", title: "Not recognised", detail: reported.text };
  }
  if (d.live_listening ?? true) return { tone: "info", title: "Listening", detail: "Perform a gesture" };
  return null;
}

/* ASL context: tells the person exactly what to do next. `resultAt` is when the newest sign was decided. */
export function deriveAslOverlay(a: AslRuntime | null, resultAt: number, now: number): Overlay | null {
  if (!a?.active) return null;
  if (a.state === "starting") return { tone: "info", title: "ASL", detail: "Starting, one moment…" };
  if (a.state !== "ready") return null;
  if (a.phase === "signing") return { tone: "warning", title: "Signing…", detail: "Lower your hands when you finish" };
  if (a.phase === "deciding") return { tone: "info", title: "Working out the word…", detail: "" };
  if (a.last && now - resultAt < RESULT_SHOW_MS) {
    return a.last.status === "accepted"
      ? { tone: "ok", title: "ASL heard", detail: `${a.last.id} · ${Math.round((a.last.confidence ?? 0) * 100)}%` }
      : { tone: "warning", title: "ASL: not recognised", detail: a.last.reason === "too_short" ? "Sign a little longer" : "Not sure, try again" };
  }
  return { tone: "info", title: "ASL ready", detail: "Raise your hand and sign" };
}

/* Remember each new result once, when it arrives. */
export function watchResults(catalogue: GestureCatalogue | null): () => void {
  let seq = dynamicStore.get()?.result_seq ?? 0;
  let captureDone = dynamicStore.get()?.capture?.phase === "done" ? dynamicStore.get()?.capture?.id : null;
  return dynamicStore.subscribe(() => {
    const d = dynamicStore.get();
    if (!d) return;
    const now = Date.now();
    if ((d.result_seq ?? 0) !== seq) {
      seq = d.result_seq ?? 0;
      if (d.label && d.state === "accepted") {
        reportedStore.set({ key: `live-${seq}`, kind: "live", at: now, label: d.label, confidence: d.confidence ?? null, text: gestureName(catalogue, d.label), accepted: true });
      }
    }
    const c = d.capture;
    if (c?.phase === "done" && c.id !== captureDone) {
      captureDone = c.id;
      const accepted = c.state === "accepted" && !!c.label;
      reportedStore.set({ key: `capture-${c.id}`, kind: "capture", at: now, label: c.label ?? null, confidence: c.confidence ?? null,
        text: accepted ? gestureName(catalogue, c.label) : describeCapture(c, catalogue, d.threshold), accepted });
    }
  });
}

const TONE = { info: "bg-black/70 text-white", ok: "bg-success text-on-primary", warning: "bg-warning text-black" } as const;

export function CameraStatus({ running }: { running: boolean }) {
  const { catalogue } = useCatalogue(running);
  const d = useStore(dynamicStore);
  const count = useStore(recordUiStore, (r) => r.count);
  const reported = useStore(reportedStore);
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => (running ? watchResults(catalogue) : undefined), [running, catalogue]);
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [running]);
  const asl = useStore(aslStore);
  const [aslAt, setAslAt] = useState(0);
  useEffect(() => {
    let segments = aslStore.get()?.segments ?? 0;
    return aslStore.subscribe(() => {
      const next = aslStore.get()?.segments ?? 0;
      if (next !== segments) { segments = next; setAslAt(Date.now()); } // a new sign was decided
    });
  }, []);
  const overlay = running ? (deriveAslOverlay(asl, aslAt, now) ?? (asl?.active ? null : deriveOverlay(d, count, reported, now))) : null;
  if (!overlay) return null;
  return (
    <div role="status" aria-live="polite" data-testid="camera-status" data-tone={overlay.tone}
      className={`absolute inset-x-0 bottom-0 flex flex-wrap items-baseline gap-x-3 px-4 py-2 ${TONE[overlay.tone]}`}>
      <span className="text-sm font-semibold">{overlay.title}</span>
      {overlay.detail && <span className="text-lg font-bold" data-testid="camera-status-detail">{overlay.detail}</span>}
      {overlay.chip && <span className="rounded border border-current px-2 text-xs" data-testid="camera-status-chip">{overlay.chip}</span>}
    </div>
  );
}
