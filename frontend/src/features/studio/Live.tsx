/* Live mode: the backend's camera, results and measurements. The browser never
   opens the camera itself; it only shows the frames the backend sends. */
import { Camera, CameraOff, KeyRound, LogOut, Square } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "../../components/ui/Button";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import { backend } from "../../lib/backend/client";
import { useStore } from "../../lib/stores/createStore";
import {
  linkStore, metricsStore, predictionHistoryStore, predictionStore, systemStore,
} from "../../lib/stores/stores";
import { announce, notify } from "../../lib/stores/ui";
import type { SessionStatus } from "../../types/api";

export const useSession = () => useStore(systemStore, (s) => s?.session ?? null);

export const CAMERA_STATUS: Record<SessionStatus["state"], [Tone, string]> = {
  off: ["off", "Camera off"], starting: ["info", "Camera starting"], running: ["ok", "Camera on"],
  stopping: ["info", "Camera stopping"], error: ["error", "Camera error"],
};

export function CameraBadge() {
  const link = useStore(linkStore, (l) => l.state);
  const session = useSession();
  const [tone, words] = link === "reconnecting" ? ["warning", "Camera state unknown"] as const
    : CAMERA_STATUS[session?.state ?? "off"];
  return <StatusBadge tone={tone}>{words}</StatusBadge>;
}

/* Start or stop, whichever applies. Also used by the phone's bottom bar. */
export function CameraButtons({ className }: { className?: string }) {
  const connected = useStore(linkStore, (l) => l.state === "connected");
  const state = useSession()?.state ?? "off";
  const [busy, setBusy] = useState(false);
  const active = state === "starting" || state === "running" || state === "stopping";

  function run(action: () => Promise<unknown>, message: string) {
    setBusy(true);
    action().then(() => announce(message), (error: Error) => notify(error.message, "error"))
      .finally(() => setBusy(false));
  }

  return active ? (
    <Button className={className} disabled={!connected || state === "stopping"}
      onClick={() => run(() => backend.stopCamera(), "Camera stopped.")}>
      <Square aria-hidden /> Stop camera
    </Button>
  ) : (
    <Button variant="primary" className={className} disabled={!connected || busy}
      onClick={() => run(() => backend.startCamera(), "Starting the camera.")}>
      <Camera aria-hidden /> Start camera
    </Button>
  );
}

export function ConnectPanel() {
  const link = useStore(linkStore);
  const [token, setToken] = useState("");
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!token.trim()) return;
    void backend.connect(token);
    setToken(""); // the field does not keep it
  }
  return (
    <Panel title="Connect the camera" aside={<StatusBadge tone="off">Not connected</StatusBadge>}>
      <p className="mb-3 text-sm">
        Start the backend with <code className="font-mono">python backend/run.py</code>, then paste the
        access token it prints. It is kept only until this page is closed or reloaded.
      </p>
      <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
        <label className="grid min-w-0 flex-1 gap-1 text-sm font-medium">
          Access token
          <input type="password" value={token} onChange={(e) => setToken(e.target.value)}
            autoComplete="off" spellCheck={false}
            className="min-h-11 w-full min-w-48 rounded-md border border-edge bg-surface px-3 font-mono" />
        </label>
        <Button type="submit" variant="primary" disabled={!token.trim() || link.state === "connecting"}>
          <KeyRound aria-hidden /> {link.state === "connecting" ? "Connecting" : "Connect"}
        </Button>
      </form>
      {link.error && <p role="alert" className="mt-3 text-sm text-error">{link.error}</p>}
    </Panel>
  );
}

function Preview({ running }: { running: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    if (!running) return;
    const close = backend.openVideo(async (frame) => {
      if (!frame) return;
      const image = await createImageBitmap(frame);
      const target = canvas.current;
      if (target) {
        target.width = image.width;
        target.height = image.height;
        target.getContext("2d")?.drawImage(image, 0, 0);
        setVisible(true);
      }
      image.close();
    });
    return () => {
      close();
      setVisible(false);
    };
  }, [running]);
  return (
    <canvas ref={canvas} role="img" aria-label="Live camera picture with detected hand skeletons"
      className={visible ? "absolute inset-0 size-full object-contain" : "hidden"} />
  );
}

function Waiting({ session }: { session: SessionStatus | null }) {
  const reconnecting = useStore(linkStore, (l) => l.state === "reconnecting");
  const state = session?.state ?? "off";
  let title = "Camera off";
  let text = "Press Start camera. Nothing is recorded or saved.";
  if (reconnecting) {
    title = "Connection lost";
    text = "Trying to reach the backend again.";
  } else if (state === "starting") {
    title = session?.stage === "camera" ? "Opening the camera" : "Starting the secure sandbox";
    text = "This takes about ten seconds.";
  } else if (state === "running") {
    title = "Waiting for the picture";
    text = "";
  } else if (state === "stopping") {
    title = "Releasing the camera";
    text = "";
  } else if (session?.error) {
    title = "The camera session stopped";
    text = session.error.message;
  }
  return (
    <div className="grid justify-items-center gap-2 p-4 text-center">
      <CameraOff className="size-8" aria-hidden />
      <p className="font-semibold">{title}</p>
      <p className="text-sm" role={session?.error ? "alert" : undefined}>{text}</p>
    </div>
  );
}

const measured = (value: number | null | undefined, unit: string) =>
  value === null || value === undefined ? "Not measured" : `${value} ${unit}`;

export function LiveCameraPanel() {
  const session = useSession();
  const running = session?.state === "running";
  const hands = useStore(predictionStore, (p) => p.filter((x) => x.label !== null).length);
  const metrics = useStore(metricsStore);
  return (
    <Panel title="Camera" aside={<CameraBadge />} flush>
      <div className="relative grid aspect-[4/3] w-full place-items-center overflow-hidden bg-well text-on-well">
        <Waiting session={session} />
        <Preview running={running} />
      </div>
      <dl className="grid grid-cols-3 gap-2 px-4 py-3 text-sm">
        <div><dt className="text-muted">Hands detected</dt>
          <dd className="font-medium tabular-nums">{running ? hands : "—"}</dd></div>
        <div><dt className="text-muted">Frames per second</dt>
          <dd className="font-medium tabular-nums">{metrics ? metrics.fps : "Not measured"}</dd></div>
        <div><dt className="text-muted">Inference latency</dt>
          <dd className="font-medium tabular-nums">{measured(metrics?.inference_ms, "ms")}</dd></div>
      </dl>
      <div className="flex flex-wrap justify-between gap-2 border-t border-line px-4 py-3">
        <CameraButtons />
        <Button variant="quiet" onClick={() => void backend.disconnect()}><LogOut aria-hidden /> Disconnect</Button>
      </div>
    </Panel>
  );
}

export function LivePerformance() {
  const metrics = useStore(metricsStore);
  const count = useStore(predictionHistoryStore, (h) => h.length);
  return (
    <Facts items={[
      ["Frames processed per second", metrics ? metrics.fps : "Not measured"],
      ["Hand detection (MediaPipe)", measured(metrics?.inference_ms, "ms")],
      ["Processing one frame", measured(metrics?.processing_ms, "ms")],
      ["Capture to result", measured(metrics?.latency_ms, "ms")],
      ["Frames skipped to stay current", metrics ? metrics.frames_skipped : "Not measured"],
      ["Changes kept in history", `${count} of 50`],
    ]} />
  );
}
