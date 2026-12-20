/* Decides what the humanoid does with what the two models report. Pure: time is passed in.

   Static (Random Forest): a label that stays for STABLE_MS is held, never restarted; anything else for
   RELEASE_MS returns to rest. Dynamic (SVM): each new accepted result_seq plays once. While it plays, other
   results are dropped (never queued), except an open hand that was not already there when it began. Geometric
   pointing is not an input here. */
import type { AslResult, DynamicRecognition, Prediction } from "../../types/api";
import { BLEND_MS } from "./pose";
import { findAsl, findEntry } from "./registry";

export const STABLE_MS = 200, RELEASE_MS = 600, STALE_MS = 1500, END_HOLD_MS = 700;
export const REPEAT_MS = 3500; // the same class reported again this soon (a pose still held) is the same gesture
export const NOTICE_MS = 2500;
const OPEN_HAND = new Set(["stop", "palm"]); // seen during a swipe as often as a real stop
const INTERRUPT_MS = 600;
/* A recorded "hold" class and the static pose that already shows it. */
const SAME_AS_HELD: Record<string, string> = { class_13: "one", class_14: "peace", class_15: "three", class_24: "like", class_25: "ok" };

/* "asl": only recognised ASL signs may move the humanoid; poses and movements from the other two models are ignored. */
export type Mode = "static" | "dynamic" | "both" | "asl";
export type Status = "slow" | "waiting" | "copying" | "playing" | "neutral" | "uncertain" | "conflict" | "unsupported";
export interface Shown { id: string; source: "static" | "dynamic" | "asl"; confidence: number | null }
export interface LiveView { shown: Shown | null; serial: number; status: Status; detail: string }

type Seen = { kind: "none" | "neutral" | "uncertain" | "conflict" } | { kind: "gesture"; label: string; score: number | null };

function read(predictions: Prediction[]): Seen {
  const recognised = predictions.filter((p) => p.status === "recognized" && p.label && p.label !== "no_gesture");
  const labels = [...new Set(recognised.map((p) => p.label as string))];
  if (labels.length > 1) return { kind: "conflict" };
  if (labels.length === 1) {
    return { kind: "gesture", label: labels[0] as string, score: Math.max(...recognised.map((p) => p.score ?? 0)) };
  }
  if (predictions.some((p) => p.status === "uncertain")) return { kind: "uncertain" };
  if (predictions.some((p) => p.status === "no_gesture" || p.label === "no_gesture")) return { kind: "neutral" };
  return { kind: "none" };
}

export class LiveImitation {
  private predictions: Prediction[] = [];
  private predictionsAt = -Infinity;
  private key = "";
  private since = 0;
  private shown: Shown | null = null;
  private serial = 0;
  private playingUntil = 0;
  private lastNow = 0;
  private listeners = new Set<(shown: Shown | null, now: number) => void>();
  private openAtStart = false;
  private lastSeq: number | null = null;
  private lastAsl = -1;
  private last: { id: string; at: number } | null = null; // the last dynamic result, to spot repeats
  private notice: { status: Status; detail: string; until: number } | null = null;
  private mode: Mode = "both";
  private fps: number | null = null;
  private slow = false;
  private coach: string | null = null;
  private ignore: string | null = null; // after a reset, the gesture still in view is not copied again

  /* Told whenever the humanoid starts showing something new, and when it returns to rest (null). */
  subscribe(listener: (shown: Shown | null, now: number) => void): () => void {
    this.listeners.add(listener);
    return () => { this.listeners.delete(listener); };
  }

  onPredictions(predictions: Prediction[], now: number): void {
    this.lastNow = now;
    this.predictions = predictions;
    this.predictionsAt = now;
  }

  onDynamic(result: DynamicRecognition | null, now: number): void {
    this.lastNow = now;
    const seq = result?.result_seq;
    if (!result) return;
    this.coach = result.coach?.message ?? null;
    const quality = result.capture_quality;
    if (quality) {
      this.fps = quality.fps;
      this.slow = quality.ok === false;
    }
    if (seq === undefined) return;
    if (this.mode === "static" || this.mode === "asl") { // movements are not wanted: only keep our place in the sequence
      this.lastSeq = this.lastSeq === null || seq < this.lastSeq ? seq : Math.max(seq, this.lastSeq);
      return;
    }
    if (this.lastSeq === null || seq < this.lastSeq) { // what happened before we were watching is stale
      this.lastSeq = seq;
      return;
    }
    if (seq === this.lastSeq) return;
    this.lastSeq = seq;
    if ((result.age_s ?? 0) * 1000 > STALE_MS) return;
    if (result.state !== "accepted") {
      if (result.state === "low_confidence") this.say("uncertain", "Movement seen but not clear enough: make it a little larger and slower, then pause", now);
      return;
    }
    const entry = findEntry(result.label);
    if (!entry || entry.source !== "dynamic") return;
    const repeat = this.last?.id === entry.id && now - this.last.at < REPEAT_MS;
    if (repeat || now < this.playingUntil) {
      if (repeat) this.last = { id: entry.id, at: now };
      return;
    }
    this.last = { id: entry.id, at: now };
    if (!entry.animation) {
      this.say("unsupported", `${entry.name} (${entry.id}) has no animation yet`, now);
      return;
    }
    if (this.shown?.source === "static" && SAME_AS_HELD[entry.id] === this.shown.id) return;
    const seen = read(this.predictions);
    this.openAtStart = seen.kind === "gesture" && OPEN_HAND.has(seen.label);
    this.show({ id: entry.id, source: "dynamic", confidence: result.confidence });
    this.playingUntil = now + BLEND_MS + entry.animation.ms + END_HOLD_MS;
  }

  /* An accepted ASL word. Plays its animation once when one exists; a word without one is said so, never approximated. */
  onAsl(result: AslResult | null, serial: number, now: number): void {
    this.lastNow = now;
    if (!result || serial === this.lastAsl) return;
    this.lastAsl = serial;
    if (result.status !== "accepted" || !result.id) return;
    const entry = findAsl(result.id);
    if (!entry?.animation) {
      this.say("unsupported", `${result.id}: recognised, but the humanoid has no animation for this sign`, now);
      return;
    }
    this.show({ id: entry.id, source: "asl", confidence: result.confidence });
    this.playingUntil = now + BLEND_MS + entry.animation.ms + END_HOLD_MS;
  }

  /* Which model drives the humanoid. Switching starts from rest. */
  setMode(mode: Mode): void {
    if (mode === this.mode) return;
    this.mode = mode;
    this.reset();
    this.ignore = null;
  }

  /* The Reset button and every STOP. */
  reset(): void {
    const seen = read(this.predictions);
    this.ignore = seen.kind === "gesture" ? seen.label : null;
    this.playingUntil = 0;
    this.notice = null;
    this.show(null);
  }

  tick(now: number): LiveView {
    this.lastNow = now;
    let seen: Seen = this.mode === "asl" || now - this.predictionsAt > STALE_MS ? { kind: "none" } : read(this.predictions);
    const key = seen.kind === "gesture" ? seen.label : seen.kind;
    if (key !== this.key) {
      this.key = key;
      this.since = now;
    }
    const held = now - this.since;
    if (this.ignore) {
      if (seen.kind === "gesture" && seen.label === this.ignore) seen = { kind: "neutral" };
      else if (held >= RELEASE_MS || seen.kind === "gesture") this.ignore = null;
    }
    if (seen.kind === "none" && held >= RELEASE_MS) this.last = null; // the hand left: the same gesture counts again

    if (now < this.playingUntil) {
      if (seen.kind === "gesture" && seen.label === "stop") {
        if (!this.openAtStart && held >= INTERRUPT_MS) this.playingUntil = 0; // only a new, steady stop, not a palm
      } else if (seen.kind !== "none") this.openAtStart = false;
    }
    if (now >= this.playingUntil) {
      if (this.mode === "asl") { // signs only: a pose or movement is never copied, and a finished sign returns to rest
        if (this.shown) this.show(null);
      } else if (seen.kind === "gesture" && this.mode === "dynamic") {
        if (this.shown?.source === "dynamic" || this.shown?.source === "static") this.show(null); // only movements here
      } else if (seen.kind === "gesture") {
        if (held >= STABLE_MS) {
          if (findEntry(seen.label)?.animation) {
            if (this.shown?.source !== "static" || this.shown.id !== seen.label) {
              this.show({ id: seen.label, source: "static", confidence: seen.score });
            } else this.shown = { ...this.shown, confidence: seen.score }; // held: same serial, nothing restarts
          } else this.say("unsupported", `${seen.label} has no animation yet`, now);
        } else if (this.shown?.source === "dynamic") this.show(null);
      } else if (this.shown?.source === "dynamic" || held >= RELEASE_MS) this.show(null);
    }
    return this.view(seen, now);
  }

  private show(shown: Shown | null): void {
    if (shown === null && this.shown === null) return;
    this.shown = shown;
    this.serial += 1;
    this.listeners.forEach((listener) => listener(shown, this.lastNow));
  }

  private say(status: Status, detail: string, now: number): void {
    this.notice = { status, detail, until: now + NOTICE_MS };
  }

  private view(seen: Seen, now: number): LiveView {
    const base = { shown: this.shown, serial: this.serial };
    if (now < this.playingUntil) return { ...base, status: "playing", detail: "Playing the recognised movement once" };
    if (this.notice && now < this.notice.until) return { ...base, status: this.notice.status, detail: this.notice.detail };
    if (this.mode === "asl") return { ...base, status: "waiting", detail: "Sign an ASL word to the camera" };
    if (this.coach && this.mode !== "static" && (this.mode === "dynamic" || !this.shown)) {
      return { ...base, status: "uncertain", detail: this.coach };
    }
    if (seen.kind === "conflict") return { ...base, status: "conflict", detail: "Two hands show different gestures: show one" };
    if (seen.kind === "uncertain") {
      return { ...base, status: "uncertain", detail: "Not sure what that is: keep your whole hand in view and hold still" };
    }
    if (seen.kind === "neutral") return { ...base, status: "neutral", detail: "No gesture: resting" };
    if (this.slow && !this.shown) {
      return { ...base, status: "slow", detail: `Camera processing is slow (${this.fps ?? "?"} frames/s): movements may not be recognised. Close other heavy programs or tabs` };
    }
    if (this.shown) return { ...base, status: "copying", detail: "Holding your pose" };
    return { ...base, status: "waiting", detail: "Show a gesture to the camera" };
  }
}
