/* One practice attempt = a time window in which the chosen gesture should be recognised by the model that owns it. */
import { useCallback, useEffect, useRef, useState } from "react";
import type { LiveView } from "../imitation/live";
import type { Entry } from "../imitation/registry";
import { load, record, type Book } from "./attempts";

export const WINDOW_MS = { static: 6000, dynamic: 9000 } as const;
export interface Attempt { forId: string | null; state: "idle" | "running" | "recognised" | "missed"; until: number; saw: string | null; advice: string | null }
const IDLE: Attempt = { forId: null, state: "idle", until: 0, saw: null, advice: null };

export function usePractice(target: Entry | null, view: LiveView, running: boolean) {
  const [book, setBook] = useState<Book>(load);
  const [raw, setAttempt] = useState<Attempt>(IDLE);
  const attempt: Attempt = raw.forId === (target?.id ?? null) ? raw : IDLE; // an attempt belongs to its gesture
  const seen = useRef<string | null>(null);
  const advice = useRef<string | null>(null);
  const ended = useRef(false);

  useEffect(() => {
    if (attempt.state !== "running") return;
    if (view.shown) seen.current = view.shown.id;
    if (view.status === "uncertain" || view.status === "slow") advice.current = view.detail;
  }, [attempt.state, view]);

  const finish = useCallback((recognised: boolean) => {
    if (!target || ended.current) return;
    ended.current = true;
    setBook((b) => record(b, target.id, recognised));
    setAttempt((a) => ({ ...a, state: recognised ? "recognised" : "missed", saw: seen.current, advice: advice.current }));
  }, [target]);

  useEffect(() => {
    if (attempt.state !== "running" || !target) return undefined;
    if (view.shown?.id === target.id) { finish(true); return undefined; }
    const timer = setTimeout(() => finish(false), Math.max(0, attempt.until - performance.now()));
    return () => clearTimeout(timer);
  }, [attempt.state, attempt.until, target, view.shown?.id, finish]);

  const start = useCallback(() => {
    if (!target || !running) return;
    seen.current = null; advice.current = null; ended.current = false;
    setAttempt({ forId: target.id, state: "running", until: performance.now() + (target.source === "dynamic" ? WINDOW_MS.dynamic : WINDOW_MS.static), saw: null, advice: null });
  }, [target, running]);

  return { book, setBook, attempt, start };
}
