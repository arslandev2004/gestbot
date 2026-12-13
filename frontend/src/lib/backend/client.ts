/* The real backend: REST for commands, /ws/events for results, /ws/video for the
   preview. The access token lives only in this object, so it is gone when the
   page is reloaded. It is never stored, logged or put in an address. */
import type { RobotCommandResult, ServerEvent, SessionStatus } from "../../types/api";
import type { RobotCommand } from "../gestures";
import { createEventApplier } from "../realtime/applyEvent";
import type { GestroClient } from "../realtime/client";
import {
  linkStore, predictionStore, resetStores, robotStore, systemStore,
} from "../stores/stores";
import { announce, notify, preferenceStore } from "../stores/ui";

/* The built app is served by the backend itself. Only the development servers
   are somewhere else (and need GESTRO_ALLOWED_ORIGINS on the backend). */
const base = () => (import.meta.env.DEV || location.port === "4173"
  ? "http://127.0.0.1:8000" : location.origin);
const socketUrl = (path: string) => base().replace(/^http/, "ws") + path;

const RETRY_MS = [500, 1000, 2000, 4000, 5000];

export class BackendError extends Error {
  constructor(readonly status: number, readonly code: string, message: string) {
    super(message);
  }
}

export class BackendClient implements GestroClient {
  readonly mode = "backend";
  private token: string | null = null;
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

  /* The Testing Lab's requests. */
  lab<Result>(path: string, method = "GET", body?: unknown): Promise<Result> {
    return this.request<Result>(`/lab${path}`, method, body);
  }

  /* An export file. The token travels in a header, so a plain link cannot be used. */
  async labFile(path: string): Promise<Blob> {
    const response = await fetch(`${base()}/api/v1/lab${path}`, {
      headers: { Authorization: `Bearer ${this.token}` }, cache: "no-store",
      signal: AbortSignal.timeout(35_000),
    }).catch(() => null);
    if (!response?.ok) throw new BackendError(response?.status ?? 0, "EXPORT", "The export failed.");
    return response.blob();
  }

  private async request<Result>(path: string, method = "GET", body?: unknown): Promise<Result> {
    let response: Response;
    try {
      response = await fetch(`${base()}/api/v1${path}`, {
        method,
        headers: { Authorization: `Bearer ${this.token}`,
          ...(body ? { "Content-Type": "application/json" } : {}) },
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
      if (response.status === 401) {
        throw new BackendError(401, "AUTHENTICATION_FAILED", "That token was not accepted.");
      }
      throw new BackendError(response.status, error?.code ?? "ERROR",
        error?.message ?? `The request failed (${response.status}).`);
    }
    return data as Result;
  }

  async connect(token: string): Promise<boolean> {
    this.close();
    this.token = token.trim();
    linkStore.set({ state: "connecting", error: null });
    try {
      await this.request("/system/status"); // a wrong token fails here, with a clear reason
    } catch (error) {
      this.end((error as Error).message);
      return false;
    }
    resetStores(); // nothing simulated is carried into the live view
    linkStore.set({ state: "connecting", error: null });
    this.openEvents();
    return true;
  }

  /* Forget the token and go back to simulation mode. */
  async disconnect(): Promise<void> {
    if (this.token) await this.stopCamera().catch(() => undefined);
    this.end(null);
  }

  private end(error: string | null): void {
    this.close();
    this.token = null;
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
    socket.onopen = () => socket.send(JSON.stringify({ type: "auth", token: this.token }));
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
        this.end("The token is no longer valid. A restarted backend prints a new one.");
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

  private async robotCommand(command: "stop" | "resume"): Promise<RobotCommandResult> {
    const result = await this.request<RobotCommandResult>(`/robot/${command}`, "POST");
    robotStore.set(result);
    return result;
  }

  async command(command: RobotCommand): Promise<RobotCommandResult> {
    const result = await this.request<RobotCommandResult>("/robot/command", "POST", { command });
    robotStore.set(result);
    return result;
  }

  stopRobot(): Promise<RobotCommandResult> {
    return this.robotCommand("stop");
  }

  resumeRobot(): Promise<RobotCommandResult> {
    return this.robotCommand("resume");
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
      socket.onopen = () => {
        socket.send(JSON.stringify({ type: "auth", token: this.token }));
        next();
      };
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
