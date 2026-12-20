/* The real backend: REST for commands, /ws/events for results, /ws/video for the
   preview. */
import type { Interaction, RobotCommandResult, ServerEvent, SessionStatus } from "../../types/api";
import type { RobotCommand } from "../gestures";
import type { GestureCatalogue, GestureRegistry } from "../catalogue";
import { createEventApplier } from "../realtime/applyEvent";
import type { GestroClient } from "../realtime/client";
import {
  dynamicStore, linkStore, predictionStore, resetStores, robotStore, systemStore,
} from "../stores/stores";
import { announce, notify, preferenceStore } from "../stores/ui";

/* The built app is served by the backend itself. Only the development servers
   are somewhere else (and need GESTRO_ALLOWED_ORIGINS on the backend). */
export const apiBase = () => (import.meta.env.DEV || location.port === "4173"
  ? "http://127.0.0.1:8000" : location.origin);
const socketUrl = (path: string) => apiBase().replace(/^http/, "ws") + path;

const RETRY_MS = [500, 1000, 2000, 4000, 5000];

export class BackendError extends Error {
  constructor(readonly status: number, readonly code: string, message: string) {
    super(message);
  }
}

export class BackendClient implements GestroClient {
  readonly mode = "backend";
  private linked = false;
  private socket: WebSocket | null = null;
  private retry: ReturnType<typeof setTimeout> | undefined;
  private attempts = 0;
  private listeners = new Set<(event: ServerEvent) => void>();

  subscribe(listener: (event: ServerEvent) => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  /* A local training-video demonstration of a dynamic class (served from this computer only). */
  dynamicExampleUrl(number: number): string {
    return `${apiBase()}/api/v1/dynamic/examples/${number}`;
  }

  startDynamicCapture(seconds: number): Promise<{ id: number }> {
    return this.request("/dynamic/capture", "POST", { seconds });
  }

  dynamicPosterUrl(number: number): string {
    return `${apiBase()}/api/v1/dynamic/posters/${number}`;
  }

  dynamicVideoUrl(number: number): string {
    return `${apiBase()}/api/v1/dynamic/videos/${number}`;
  }

  dynamicCatalogue(): Promise<GestureCatalogue> {
    return this.request("/dynamic/catalogue");
  }

  /* Live listening: classify the latest frames in the background (experimental, shadow only). */
  setDynamicLive(enabled: boolean): Promise<{ live_listening: boolean }> {
    return this.request("/dynamic/live", "POST", { enabled });
  }

  gestureRegistry(): Promise<GestureRegistry> {
    return this.request("/gestures/registry");
  }

  /* Opt in (or out) of letting named dynamic classes drive the robot from a timed test. Off by default. */
  setDynamicInteraction(enabled: boolean, classes: number[]): Promise<{ enabled: boolean; classes: number[] }> {
    return this.request("/dynamic/interaction", "POST", { enabled, classes });
  }

  dynamicExamples(): Promise<{ available: number[]; videos?: number[]; source: string }> {
    return this.request("/dynamic/examples");
  }

  /* The Testing Lab's requests. */
  lab<Result>(path: string, method = "GET", body?: unknown): Promise<Result> {
    return this.request<Result>(`/lab${path}`, method, body);
  }

  /* An export file. */
  async labFile(path: string): Promise<Blob> {
    const response = await fetch(`${apiBase()}/api/v1/lab${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(35_000),
    }).catch(() => null);
    if (!response?.ok) throw new BackendError(response?.status ?? 0, "EXPORT", "The export failed.");
    return response.blob();
  }

  private async request<Result>(path: string, method = "GET", body?: unknown): Promise<Result> {
    let response: Response;
    try {
      response = await fetch(`${apiBase()}/api/v1${path}`, {
        method,
        headers: body ? { "Content-Type": "application/json" } : {},
        body: body ? JSON.stringify(body) : undefined,
        signal: AbortSignal.timeout(35_000),
        cache: "no-store",
      });
    } catch {
      throw new BackendError(0, "UNREACHABLE", "The backend did not answer. Is it running?");
    }
    const data: unknown = await response.json().catch(() => null);
    if (!response.ok) {
      const error = (data as { error?: { code?: string; message?: string } } | null)?.error;
      throw new BackendError(response.status, error?.code ?? "ERROR",
        error?.message ?? `The request failed (${response.status}).`);
    }
    return data as Result;
  }

  async connect(): Promise<boolean> {
    this.close();
    linkStore.set({ state: "connecting", error: null });
    try {
      await this.request("/system/status"); // fails here, with a clear reason, if it is not running
    } catch (error) {
      this.end((error as Error).message);
      return false;
    }
    this.linked = true;
    resetStores(); // nothing simulated is carried into the live view
    linkStore.set({ state: "connecting", error: null });
    this.openEvents();
    return true;
  }

  /* Go back to simulation mode. */
  async disconnect(): Promise<void> {
    if (this.linked) await this.stopCamera().catch(() => undefined);
    this.end(null);
  }

  private end(error: string | null): void {
    this.close();
    this.linked = false;
    resetStores();
    linkStore.set({ state: "off", error });
  }

  private close(): void {
    clearTimeout(this.retry);
    const socket = this.socket;
    this.socket = null;
    socket?.close();
  }

  private openEvents(): void {
    const apply = createEventApplier({ onlyChanges: true }); // sequence numbers restart per server run
    const socket = new WebSocket(socketUrl("/ws/events"));
    this.socket = socket;
    socket.onmessage = (message) => {
      if (socket !== this.socket) return;
      const event = JSON.parse(String(message.data)) as ServerEvent;
      if (linkStore.get().state !== "connected") {
        this.attempts = 0;
        linkStore.set({ state: "connected", error: null });
        announce("Connected to the backend.");
      }
      apply(event);
      if (event.type === "application.error") notify(event.payload.message, "error");
      this.listeners.forEach((listener) => listener(event));
    };
    socket.onclose = (closed) => {
      if (socket !== this.socket) return; // closed on purpose
      this.socket = null;
      if (closed.code === 1008) {
        this.end("The backend refused the connection.");
        return;
      }
      this.lost();
    };
  }

  /* Without the backend the robot's state is unknown: show it as halted. */
  private lost(): void {
    if (linkStore.get().state !== "reconnecting") announce("Connection lost. The robot is stopped.", true);
    linkStore.set({ state: "reconnecting", error: "Connection lost. Trying again." });
    predictionStore.set([]);
    dynamicStore.set(null);
    systemStore.reset();
    robotStore.set((r) => ({ ...r, state: "disconnected", latched: true, reason: "connection_lost" }));
    const wait = RETRY_MS[Math.min(this.attempts++, RETRY_MS.length - 1)];
    this.retry = setTimeout(() => this.openEvents(), wait);
  }

  startCamera(): Promise<SessionStatus> {
    return this.request("/session/start", "POST", { skeleton: preferenceStore.get().skeleton });
  }

  stopCamera(): Promise<SessionStatus> {
    return this.request("/session/stop", "POST");
  }

  private async robotCommand(command: "stop" | "resume" | "reset"): Promise<RobotCommandResult> {
    const result = await this.request<RobotCommandResult>(`/robot/${command}`, "POST");
    robotStore.set(result);
    return result;
  }

  setDestination(house: number): Promise<RobotCommandResult> {
    return this.request("/robot/destination", "POST", { house });
  }

  async command(command: RobotCommand): Promise<RobotCommandResult> {
    const result = await this.request<RobotCommandResult>("/robot/command", "POST", { command });
    robotStore.set(result);
    return result;
  }

  observe(on: boolean): Promise<{ observing: boolean }> {
    return this.request("/interaction/observe", "POST", { on });
  }

  interaction(patch?: Partial<Pick<Interaction, "mode" | "sources" | "dynamic" | "swap_directions">>): Promise<Interaction> {
    return patch ? this.request("/interaction", "POST", patch) : this.request("/interaction");
  }

  stopRobot(): Promise<RobotCommandResult> {
    return this.robotCommand("stop");
  }

  resumeRobot(): Promise<RobotCommandResult> {
    return this.robotCommand("resume");
  }

  resetRobot(): Promise<RobotCommandResult> {
    return this.robotCommand("reset");
  }

  /* The preview. One frame is asked for only after the last one was shown, so a
     slow browser gets fewer frames instead of old ones. Returns a stop function. */
  openVideo(show: (frame: Blob | null) => Promise<void> | void): () => void {
    let socket: WebSocket;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    const next = () => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: "next", skeleton: preferenceStore.get().skeleton }));
      }
    };
    const open = () => {
      socket = new WebSocket(socketUrl("/ws/video"));
      socket.onopen = next;
      socket.onmessage = (message) => {
        if (typeof message.data === "string") {
          void show(null);
          timer = setTimeout(next, 200);
        } else {
          Promise.resolve(show(message.data as Blob)).catch(() => undefined).finally(next);
        }
      };
      socket.onclose = () => {
        if (!stopped) timer = setTimeout(open, 1000);
      };
    };
    open();
    return () => {
      stopped = true;
      clearTimeout(timer);
      socket.close();
    };
  }
}

export const backend = new BackendClient();
