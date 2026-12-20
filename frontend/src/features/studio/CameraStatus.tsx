/* What Gestro is doing right now, drawn on the camera picture: get ready, perform, cooldown, and what you just performed. */
import { useEffect, useState } from "react";
import { gestureName, useCatalogue, type GestureCatalogue } from "../../lib/catalogue";
import { recordUiStore } from "../../lib/liveView";
import { createStore, useStore } from "../../lib/stores/createStore";
import { aslStore, dynamicStore } from "../../lib/stores/stores";
import { deriveAslGuidance, type Guidance } from "../academy/aslGuidance";
import { aslPageOpen, useAslGuidance } from "../academy/useAslGuidance";
import type { AslRuntime, DynamicRecognition } from "../../types/api";
import { describeCapture } from "./DynamicRecord";

export const RESULT_SHOW_MS = 4000;
export const COOLDOWN_MS = 2000; // the backend ignores the same movement for 2 s after a live result

export interface Reported { key: string; kind: "live" | "capture"; at: number; label: string | null; confidence: number | null; text: string; accepted: boolean }
export const reportedStore = createStore<Reported | null>(null);

export interface Overlay { tone: "info" | "ok" | "warning"; title: string; detail: string; chip?: string; busy?: boolean }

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

/* ASL context: the same guidance the ASL panel shows, as a short caption on the camera picture. */
export function aslOverlay(g: Guidance): Overlay {
  return { tone: g.tone === "error" ? "warning" : g.tone, title: "", detail: g.caption, chip: g.chip, busy: g.busy };
}

/* Kept for callers that hold a runtime snapshot: `resultAt` is when the newest sign was decided. */
export function deriveAslOverlay(a: AslRuntime | null, resultAt: number, now: number): Overlay | null {
  if (!a?.active) return null;
  return aslOverlay(deriveAslGuidance({ running: true, runtime: a, resultAt, startedAt: 0, now }));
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

const TONE = { info: "bg-black/65 text-white", ok: "bg-success/90 text-on-primary", warning: "bg-warning/90 text-black" } as const;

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
  const guidance = useAslGuidance(running);
  const onAslPage = useStore(aslPageOpen);
  // On the ASL page the caption is always about ASL (including "switching on" and a failure); elsewhere it follows the movement models.
  const overlay = running ? (asl?.active || onAslPage ? aslOverlay(guidance) : deriveOverlay(d, count, reported, now)) : null;
  if (!overlay) return null;
  /* One slim line over the bottom of the picture: short text and a timer. Longer guidance lives in the panel. */
  return (
    <div role="status" aria-live="polite" data-testid="camera-status" data-tone={overlay.tone}
      className={`pointer-events-none absolute inset-x-2 bottom-2 flex items-center gap-2 rounded-md px-2.5 py-1 text-sm backdrop-blur-sm ${TONE[overlay.tone]}`}>
      {overlay.busy && <span aria-hidden className="size-2 shrink-0 rounded-full bg-current motion-safe:animate-pulse" />}
      {overlay.title && <span className="shrink-0 text-xs opacity-80">{overlay.title}</span>}
      <span className="min-w-0 flex-1 truncate font-semibold" title={overlay.detail} data-testid="camera-status-detail">{overlay.detail}</span>
      {overlay.chip && <span className="shrink-0 rounded bg-black/25 px-1.5 text-xs font-semibold tabular-nums" data-testid="camera-status-chip">{overlay.chip}</span>}
    </div>
  );
}
