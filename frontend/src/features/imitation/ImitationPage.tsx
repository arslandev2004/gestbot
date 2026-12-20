/* Humanoid Studio: the Gestro demonstration. One camera session, one humanoid, three activities:
   Live Imitation (the humanoid copies what the trained models recognise), Gesture Academy (learn and practise) and
   Teach & Replay (record accepted gestures and replay them). Nothing here moves the delivery robot. */
import { Hand, Mic, MicOff } from "lucide-react";
import { lazy, type ReactNode, memo, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import { ImmersiveStage } from "../../components/immersive/ImmersiveStage";
import { immersiveStore } from "../../components/immersive/store";
import { HandIllustration } from "../../components/hand/HandIllustration";
import { ReleaseNotice } from "../../components/robot/StopControls";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { backend } from "../../lib/backend/client";
import { SOURCES } from "../../lib/recognition/unified";
import { useStore } from "../../lib/stores/createStore";
import { dynamicStore, isLive, linkStore, metricsStore, predictionStore, robotStore } from "../../lib/stores/stores";
import { Browser, PracticePanel, resetBook } from "../academy/Academy";
import { AslTest } from "../academy/AslTest";
import { usePractice } from "../academy/usePractice";
import { ImmersiveCamera } from "../studio/ImmersiveCamera";
import { CameraButtons, ConnectPanel, LiveCameraPanel, useSession } from "../studio/Live";
import { Diagnostics } from "./Diagnostics";
import type { Request } from "./ImitationView";
import type { Mode, Shown, Status } from "./live";
import { findAny, type Entry } from "./registry";
import { canSpeak, silence, speak, speakStore } from "./speech";
import { Teach } from "./Teach";
import { useLiveImitation } from "./useLiveImitation";

const ImitationView = lazy(() => import("./ImitationView"));
export type Activity = "live" | "academy" | "teach" | "asl";
const ACTIVITIES: { id: Activity; label: string }[] = [{ id: "live", label: "Live Imitation" }, { id: "academy", label: "Gesture Academy" }, { id: "teach", label: "Teach & Replay" }, { id: "asl", label: "ASL Test" }];
const HINTS: Record<Activity, string> = { live: "Show a gesture to the camera and the humanoid copies it.",
  academy: "Pick a gesture, watch the humanoid show it, then try it yourself.",
  teach: "Record gestures in order, then watch the humanoid replay them.", asl: "Sign in front of the camera and see which word the model hears." };
const MODES: { id: Mode; label: string; hint: string }[] = [
  { id: "both", label: "Both", hint: "Poses and movements" },
  { id: "static", label: "Hand poses", hint: "Hold a hand shape still" },
  { id: "dynamic", label: "Hand movements", hint: "Make a motion once" },
];
const WORDS: Record<Status, string> = { slow: "Camera too slow for movements", waiting: "Waiting for a gesture", copying: "Copying your pose",
  playing: "Playing your movement", neutral: "Neutral", uncertain: "Not sure, not copied", conflict: "Two different gestures", unsupported: "Not supported yet" };
const TONE: Record<Status, "ok" | "warning" | "off"> = { slow: "warning", waiting: "off", copying: "ok", playing: "ok", neutral: "off",
  uncertain: "warning", conflict: "warning", unsupported: "warning" };

/* While this page watches, camera gestures must not drive the delivery robot. Recognition events renew the
   request too, because a browser slows timers in a background tab. */
function useObserveOnly(live: boolean) {
  useEffect(() => {
    if (!live) return undefined;
    let asked = 0;
    const ask = () => { asked = Date.now(); void backend.observe(true).catch(() => undefined); };
    ask();
    const timer = setInterval(ask, 2000);
    const off = predictionStore.subscribe(() => { if (Date.now() - asked > 2000) ask(); });
    return () => { clearInterval(timer); off(); void backend.observe(false).catch(() => undefined); };
  }, [live]);
}

function ModeSwitch({ mode, onChange, compact }: { mode: Mode; onChange: (mode: Mode) => void; compact?: boolean }) {
  return (
    <div role="radiogroup" aria-label="What the humanoid copies" className={`inline-flex rounded-lg border border-line ${compact ? "bg-sunken p-0.5" : "bg-surface p-1"}`}>
      {MODES.map((m) => (
        <button key={m.id} type="button" role="radio" aria-checked={mode === m.id} title={m.hint} data-testid={`mode-${m.id}`} onClick={() => onChange(m.id)}
          className={`${compact ? "min-h-9" : "min-h-9"} rounded-md px-3 text-sm font-semibold transition-colors ${mode === m.id ? "bg-primary text-on-primary" : "text-muted hover:text-text"}`}>{m.label}</button>
      ))}
    </div>
  );
}

/* The last gestures Gestro accepted, newest first. */
const Recent = memo(function Recent({ controller }: { controller: ReturnType<typeof useLiveImitation>["controller"] }) {
  const [items, setItems] = useState<{ key: number; name: string; kind: string; at: string }[]>([]);
  useEffect(() => controller.subscribe((shown: Shown | null) => {
    if (!shown) return;
    const name = findAny(shown.id)?.name ?? shown.id;
    setItems((old) => [{ key: Date.now() + Math.random(), name, kind: shown.source === "static" ? "pose" : shown.source === "asl" ? "sign" : "movement", at: new Date().toLocaleTimeString() }, ...old].slice(0, 6));
  }), [controller]);
  return (
    <Panel title="Recognised recently">
      {items.length === 0 ? <p className="text-sm text-muted">Nothing yet.</p> : (
        <ol className="grid gap-1 text-sm" data-testid="recent">
          {items.map((i) => <li key={i.key} className="flex justify-between gap-2"><span>{i.name} <span className="text-muted">({i.kind})</span></span><span className="text-muted">{i.at}</span></li>)}
        </ol>
      )}
    </Panel>
  );
});

export function ImitationWorkspace({ fixed, header }: { fixed?: Activity; header?: ReactNode }) {
  const live = useStore(linkStore, isLive);
  const session = useSession();
  const running = session?.state === "running";
  const latched = useStore(robotStore, (r) => r.latched);
  const metrics = useStore(metricsStore);
  const pointing = useStore(predictionStore).find((p) => p.finger_direction)?.finger_direction;
  const dynamic = useStore(dynamicStore);
  const [params, setParams] = useSearchParams();
  const activity = fixed ?? (ACTIVITIES.find((a) => a.id === params.get("activity"))?.id ?? "live") as Activity;
  const [mode, setMode] = useState<Mode>("both");
  /* In the ASL activity only ASL signs may move the humanoid, never a pose or a movement. */
  const { view, reset, controller } = useLiveImitation(activity === "asl" ? "asl" : mode);
  const [override, setOverride] = useState<{ id: string | null; nonce: number; once: boolean } | null>(null);
  const [target, setTarget] = useState<Entry | null>(null);
  const [mirror, setMirror] = useState(true);
  const [failed, setFailed] = useState(() => !("WebGL2RenderingContext" in window));
  const fail = useCallback(() => setFailed(true), []);
  const nonce = useRef(0);
  const practice = usePractice(target, view, running);
  useObserveOnly(live);
  const speaking = useStore(speakStore);
  /* Say the name of what the humanoid starts showing. ASL words are spoken by the ASL Test itself (also those the rig cannot sign). */
  useEffect(() => controller.subscribe((shown) => {
    if (shown && shown.source !== "asl") speak(findAny(shown.id)?.name ?? shown.id);
  }), [controller]);
  useEffect(() => { if (latched) silence(); }, [latched]);

  const go = (id: Activity) => { setParams(id === "live" ? {} : { activity: id }, { replace: true }); setOverride(null); };
  /* A STOP freezes the hand; releasing it returns to rest, never to the old gesture. */
  useEffect(() => robotStore.subscribe(() => { if (robotStore.get().latched) { setOverride(null); reset(); } }), [reset]);

  const play = useCallback((entry: Entry) => { nonce.current += 1; setOverride({ id: entry.id, nonce: -nonce.current, once: false }); }, []);
  const cue = useCallback((id: string | null | "live") => {
    if (id === "live") { setOverride(null); reset(); return; }
    nonce.current += 1;
    setOverride({ id, nonce: -nonce.current, once: true });
    if (id) speak(findAny(id)?.name ?? id); // a replayed gesture is announced once, as a live one is
  }, [reset]);
  const toLive = () => { setOverride(null); reset(); };
  const practise = useCallback((entry: Entry) => { setOverride(null); setTarget(entry); setMode(entry.source === "dynamic" ? "dynamic" : "static"); }, []);

  const shownId = override ? override.id : view.shown?.id ?? null;
  const serial = override ? override.nonce : view.serial;
  const request = useMemo<Request>(() => ({ id: shownId ?? "rest", animation: findAny(shownId)?.animation ?? null, nonce: serial, once: override ? override.once : true }),
    [shownId, serial, override]);

  const entry = findAny(shownId);
  const confidence = override ? null : view.shown?.confidence;
  const collecting = dynamic?.state === "collecting";
  const modelDown = running && dynamic?.model === "unavailable";
  const recognition = override ? "Demonstration, not recognition" : !live ? "Not connected" : !running ? "Camera off" : WORDS[view.status];
  const facts: [string, string, string][] = [
    ["gesture", "Gesture", entry ? `${entry.name} (${entry.id})` : "None"],
    ["model", "Recognised by", override ? "None: shown by hand" : view.shown ? SOURCES[view.shown.source] : "None"],
    ["confidence", "Confidence", confidence == null ? "Not available" : `${confidence.toFixed(2)} (the model's score, not a grade)`],
    ["recognition", "Recognition", recognition],
    ["latency", "Latency", metrics?.latency_ms == null ? "Not measured" : `${Math.round(metrics.latency_ms)} ms`],
    ["robot", "Humanoid", latched ? "Stopped" : override ? "Showing a demonstration" : !view.shown ? "Resting" : view.shown.source === "dynamic" ? "Imitating a movement" : "Holding your pose"],
  ];
  const badge = latched ? <StatusBadge tone="error">Stopped</StatusBadge> : override ? <StatusBadge tone="warning">Demonstration</StatusBadge>
    : <StatusBadge tone={running ? TONE[view.status] : "off"}>{running ? WORDS[view.status] : "Not started"}</StatusBadge>;

  const immersive = useStore(immersiveStore);
  const alerts = (
    <>
      {running === false && session?.state === "error" && (
        <p role="alert" className="rounded-md border border-error p-3 text-sm">The camera stopped unexpectedly. Check that it is connected and not used by another program, then press Start camera.</p>
      )}
      {modelDown && <p role="status" className="rounded-md border border-warning p-3 text-sm">The movement model is unavailable, so only static poses are recognised.</p>}
    </>
  );

  /* ASL Recognition: the camera and the recognised word come first; no humanoid is drawn here. */
  if (fixed === "asl") {
    return (
      <div className="grid gap-3">
        {!live && <ConnectPanel />}
        {alerts}
        <AslTest running={running} />
        <Diagnostics />
      </div>
    );
  }

  /* Robot Teaching (Live Imitation and Teach & Replay): the humanoid is the stage; everything else floats over it. */
  if (fixed === "live" || fixed === "teach") {
    const entryName = entry?.name ?? (running ? WORDS[view.status] : "Camera off");
    const controls = (
      <>
        {live && <CameraButtons className="min-h-10 px-3 text-sm" />}
        <ModeSwitch mode={mode} onChange={setMode} compact />
        <label className="flex min-h-10 cursor-pointer items-center gap-2 rounded-md px-2 text-sm"><input type="checkbox" checked={mirror} onChange={(e) => setMirror(e.target.checked)} /> Mirror</label>
        {override && <Button variant="primary" className="min-h-10 px-3 text-sm" onClick={toLive}>Back to live</Button>}
        <Button className="min-h-10 px-3 text-sm" disabled={latched} onClick={toLive}>Reset pose</Button>
        {canSpeak() && (
          <button type="button" aria-pressed={speaking} data-testid="speak-toggle" aria-label={speaking ? "Voice on" : "Voice off"} title="The humanoid says each gesture it recognises"
            onClick={() => { if (speaking) silence(); speakStore.set(!speaking); }}
            className="grid size-10 place-items-center rounded-md border border-line text-muted aria-pressed:border-primary aria-pressed:bg-tint aria-pressed:text-primary">
            {speaking ? <Mic className="size-5" aria-hidden /> : <MicOff className="size-5" aria-hidden />}</button>
        )}
      </>
    );
    return (
      <div className="grid gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">{header}{badge}</div>
        {!live && <ConnectPanel />}
        {alerts}
        <div id="activity-panel" role="tabpanel" aria-labelledby={`mode-${fixed}`} className="overflow-hidden rounded-xl border border-line bg-surface shadow-1">
          <ImmersiveStage label="humanoid" camera={<ImmersiveCamera />}>
            <div className={immersive ? "relative h-full" : "relative"}>
              {failed ? <p className="p-6 text-muted">This browser cannot draw the 3D humanoid (WebGL2 is needed).</p> : (
                <Suspense fallback={<p className="grid h-96 place-items-center text-muted">Building the humanoid…</p>}>
                  <ImitationView request={request} mirror={mirror} frozen={latched} calm={collecting} ambient={!running} tall onFailure={fail} />
                </Suspense>
              )}
              {!immersive && (
                <>
                  <div data-testid="imitation-hud" className="pointer-events-none absolute top-3 left-3 z-10 flex h-14 w-64 max-w-[55%] items-center gap-3 rounded-xl border border-line bg-surface/85 px-3 backdrop-blur-sm">
                    <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-sunken">
                      {entry?.source === "static" ? <HandIllustration label={entry.id} title="" className="h-9 w-8" /> : <Hand className="size-5 text-muted" aria-hidden />}
                    </span>
                    <span className="min-w-0 flex-1 leading-tight">
                      <strong className="block truncate text-sm">{entryName}</strong>
                      <span className="block truncate text-xs text-muted" role="status" data-testid="imitation-hint">{override ? "Demonstration" : view.detail}</span>
                    </span>
                    {confidence != null && <span className="text-xs text-muted tabular-nums">{Math.round(confidence * 100)}%</span>}
                  </div>
                  <div className="absolute top-14 right-3 z-10 w-52 overflow-hidden rounded-xl border border-line bg-well shadow-2 max-sm:hidden"><ImmersiveCamera /></div>
                </>
              )}
              {fixed === "teach"
                ? <Teach controller={controller} running={running} latched={latched} onCue={cue} lead={controls} floating />
                : (
                  <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 p-3">
                    <div role="toolbar" aria-label="Live imitation" className="pointer-events-auto rise-in mx-auto flex w-fit max-w-full flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-line bg-surface/90 p-1.5 shadow-2 backdrop-blur-sm">{controls}</div>
                  </div>
                )}
            </div>
          </ImmersiveStage>
          <ReleaseNotice />
        </div>
        <details className="rounded-xl border border-line bg-surface">
          <summary className="cursor-pointer px-4 py-2.5 font-semibold">Recognition details</summary>
          <div className="grid gap-4 border-t border-line p-4">
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-3 xl:grid-cols-6" data-testid="imitation-status">
              {facts.map(([key, term, value]) => (
                <div key={key}><dt className="text-muted">{term}</dt><dd className="font-semibold" data-testid={`fact-${key}`}>{value}</dd></div>
              ))}
            </dl>
            {pointing && <p className="text-sm" data-testid="pointing">Geometric rule (not a model): pointing {pointing}. Not copied.</p>}
            <Recent controller={controller} />
          </div>
        </details>
        <Diagnostics />
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          {!fixed && <h2 className="text-xl font-semibold">Humanoid Studio</h2>}
          {header ? <div className="flex flex-wrap items-center gap-x-4 gap-y-2">{header}<p className="text-sm text-muted">{HINTS[activity]}</p></div>
            : <p className="text-sm text-muted">{HINTS[activity]}</p>}
        </div>
        {live && !fixed && <CameraButtons />}
      </header>

      <div role="tablist" hidden={fixed !== undefined} aria-label="Activity" className="flex flex-wrap gap-2 border-b border-line">
        {ACTIVITIES.map((a) => (
          <button key={a.id} type="button" role="tab" id={`tab-${a.id}`} aria-selected={activity === a.id} aria-controls="activity-panel" onClick={() => go(a.id)}
            className={`min-h-11 border-b-3 px-4 ${activity === a.id ? "border-primary font-semibold" : "border-transparent text-muted"}`}>{a.label}</button>
        ))}
      </div>

      {running === false && session?.state === "error" && (
        <p role="alert" className="rounded-md border border-error p-3 text-sm">The camera stopped unexpectedly. Check that it is connected and not used by another program, then press Start camera.</p>
      )}
      {modelDown && <p role="status" className="rounded-md border border-warning p-3 text-sm">The movement model is unavailable, so only static poses are recognised.</p>}

      <div id="activity-panel" role="tabpanel" aria-labelledby={`tab-${activity}`} className="grid gap-4">
        <div className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
          <Panel title="Humanoid" flush aside={<span className="flex items-center gap-2">{badge}
            {canSpeak() && <button type="button" aria-pressed={speaking} data-testid="speak-toggle" title="The humanoid says each gesture it recognises"
              onClick={() => { if (speaking) silence(); speakStore.set(!speaking); }}
              className="min-h-8 rounded-md border border-line px-2 text-xs font-semibold">{speaking ? "Voice on" : "Voice off"}</button>}</span>}>
            {failed ? <p className="p-6 text-muted">This browser cannot draw the 3D humanoid (WebGL2 is needed).</p> : (
              <ImmersiveStage label="humanoid" camera={<ImmersiveCamera />}
                dock={<div className="flex flex-wrap items-center gap-3 rounded-xl border border-line bg-surface/90 px-4 py-2 text-sm backdrop-blur-sm">
                  <label className="flex items-center gap-2"><input type="checkbox" checked={mirror} onChange={(e) => setMirror(e.target.checked)} /> Mirror me</label>
                  <Button disabled={latched} onClick={toLive}>Reset pose</Button></div>}>
                <Suspense fallback={<p className="grid h-72 place-items-center text-muted">Building the humanoid…</p>}>
                  <ImitationView request={request} mirror={mirror} frozen={latched} calm={collecting} ambient={!running} onFailure={fail} />
                </Suspense>
              </ImmersiveStage>
            )}
            <ReleaseNotice />
            <dl className="grid grid-cols-2 gap-x-4 gap-y-2 border-t border-line px-4 py-3 text-sm sm:grid-cols-3 xl:grid-cols-6" data-testid="imitation-status">
              {facts.map(([key, term, value]) => (
                <div key={key} className={key === "gesture" || key === "confidence" ? "col-span-2 sm:col-span-1" : ""}>
                  <dt className="text-muted">{term}</dt><dd className="font-semibold" data-testid={`fact-${key}`}>{value}</dd>
                </div>
              ))}
            </dl>
            <div className="flex flex-wrap items-center gap-3 border-t border-line px-4 py-3">
              <p className="min-w-0 flex-1 text-sm" role="status" data-testid="imitation-hint">
                {override ? "Demonstration. Recognition is paused on the humanoid." : view.detail}
                {entry?.source === "dynamic" && <span className="block text-xs text-muted">Class meaning unverified; animation compared by eye with training recordings.</span>}
                {entry?.note && <span className="block text-xs text-muted">{entry.note}</span>}
              </p>
              <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={mirror} onChange={(e) => setMirror(e.target.checked)} /> Mirror me</label>
              {override && <Button variant="primary" onClick={toLive}>Back to live</Button>}
              <Button disabled={latched} onClick={toLive}>Reset pose</Button>
            </div>
          </Panel>

          <div className="grid min-w-0 gap-4 md:max-lg:grid-cols-2">
            {live ? <LiveCameraPanel compact /> : <ConnectPanel />}
            {activity === "live" && (
              <Panel title="Live imitation">
                <div className="grid gap-3">
                  <ModeSwitch mode={mode} onChange={setMode} />
                  <ul className="grid gap-1.5 text-sm">
                    <li><strong>Pose:</strong> hold it still for a second; the humanoid holds it too.</li>
                    <li><strong>Movement:</strong> make it once at a steady pace, then pause. Lower your hand between tries.</li>
                    <li>Good light and your whole hand in view help most.</li>
                    <li className="text-muted">Gestures here never move the delivery robot. Stop freezes the humanoid.</li>
                  </ul>
                  {pointing && <p className="text-sm" data-testid="pointing">Geometric rule (not a model): pointing {pointing}. Not copied.</p>}
                  {running && dynamic?.live_listening === false && <p className="text-sm text-warning">Movement listening is off.</p>}
                </div>
              </Panel>
            )}
            {activity === "academy" && (
              <PracticePanel target={target} attempt={practice.attempt} running={running} latched={latched} onStart={practice.start} onClear={() => setTarget(null)} />
            )}
            {activity === "teach" && (
              <>
                <Teach controller={controller} running={running} latched={latched} onCue={cue} />
                <Panel title="What to record"><ModeSwitch mode={mode} onChange={setMode} />
                  <p className="mt-2 text-xs text-muted">Both records poses and movements in the order you show them.</p></Panel>
              </>
            )}
          </div>
        </div>

        {activity === "live" && <Recent controller={controller} />}
        {activity === "academy" && (
          <Browser book={practice.book} target={target} onPreview={play} onPractice={practise} latched={latched} previewId={override?.id ?? null}
            onClearBook={() => practice.setBook(resetBook())} />
        )}
        {activity === "asl" && <AslTest running={running} />}
      </div>
      <Diagnostics />
    </div>
  );
}

export function Component() { return <ImitationWorkspace />; }
