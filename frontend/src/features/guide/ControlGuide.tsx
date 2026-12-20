/* What do you want the robot to do? Organised by robot action, not by dataset class. */
import { FlaskConical, Info, Play } from "lucide-react";
import { useNavigate } from "react-router";
import { Button } from "../../components/ui/Button";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import {
  CATEGORY_NAMES, loadRegistry, useRegistry, type CatalogueGesture, type Category, type GestureRegistry, type StaticEntry,
} from "../../lib/catalogue";
import { findGesture } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { testRequestStore, type TestModelKind } from "../../lib/testRequest";
import { GestureLearn } from "./DynamicGuide";

const SECTIONS: Category[] = ["navigation", "robot_movement", "social", "system"];

export function dynamicStatus(g: CatalogueGesture): { tone: Tone; text: string } {
  if (g.robot.state === "approved") return { tone: "ok", text: "Enabled" };
  if (g.robot.state === "proposed") return { tone: "info", text: "Proposed, not enabled" };
  if (g.robot.candidate_action) return { tone: "warning", text: "Held back: needs review" };
  if (g.functional_intent) return { tone: "off", text: "Robot cannot do this yet" };
  return { tone: "off", text: "Experimental" };
}

function useTry() {
  const navigate = useNavigate();
  return (model: TestModelKind, expected: string) => {
    testRequestStore.set({ model, expected });
    navigate("/practice?section=advanced&mode=model");
  };
}

function StaticRow({ entry, tryIt }: { entry: StaticEntry; tryIt: (m: TestModelKind, e: string) => void }) {
  const g = findGesture(entry.label);
  return (
    <li className="flex flex-wrap items-center gap-2 text-sm" data-testid={`static-${entry.label}`}>
      <span className="rounded border border-line px-2 py-0.5 text-xs">Static · E8</span>
      <span className="font-medium">{g?.name ?? entry.label}</span>
      <span className="text-muted">{g?.description}</span>
      <StatusBadge tone="ok">Enabled</StatusBadge>
      <Button onClick={() => tryIt("static_e8", entry.label)}><Play aria-hidden /> Try gesture</Button>
    </li>
  );
}

function DynamicRow({ g, tryIt }: { g: CatalogueGesture; tryIt: (m: TestModelKind, e: string) => void }) {
  const status = dynamicStatus(g);
  return (
    <li className="grid gap-1 text-sm" data-testid={`dynamic-${g.class_id}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded border border-line px-2 py-0.5 text-xs">Dynamic · SVM</span>
        <span className="font-medium">{g.functional_name}</span>
        <StatusBadge tone={status.tone}>{status.text}</StatusBadge>
        <Button onClick={() => tryIt("dynamic_svm", g.label)}><Play aria-hidden /> Try gesture</Button>
      </div>
      <p>{g.summary}</p>
      <details>
        <summary className="cursor-pointer text-info">How to perform it</summary>
        <div className="pt-2"><GestureLearn gesture={g} compact /></div>
      </details>
      {g.robot.note && <p className="text-xs text-muted">{g.robot.note}</p>}
    </li>
  );
}

export function actionsIn(registry: GestureRegistry, category: Category) {
  return Object.entries(registry.actions).filter(([, a]) => a.category === category).map(([id, a]) => ({
    id, ...a,
    statics: registry.static.filter((s) => s.action === id),
    dynamics: registry.dynamic.filter((d) => d.robot.action === id || d.robot.candidate_action === id),
  }));
}

/* Dynamic gestures whose meaning is clear but whose action the robot does not have. Shown honestly, never faked. */
export function notYetSupported(registry: GestureRegistry, category: Category) {
  return registry.dynamic.filter((d) => d.category === category && !d.robot.action && !d.robot.candidate_action);
}

export function ControlGuide() {
  const live = useStore(linkStore, isLive);
  const { status, registry } = useRegistry(live);
  const tryIt = useTry();
  const experimental = registry?.dynamic.filter((d) => d.category === "experimental") ?? [];
  return (
    <div className="grid gap-5">
      <p className="flex gap-2 border-l-3 border-info py-1 pl-3 text-sm">
        <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>
          Find what you want Joint to do, then see how to ask for it. <strong>Static</strong> gestures are hand shapes you hold;
          <strong> dynamic</strong> gestures are movements. Static gestures control the robot today. Dynamic gestures are <strong>proposed</strong>:
          they never move the robot unless you switch on a test in the Testing Lab, and Stop always works first.
        </span>
      </p>
      <p className="text-xs text-muted" data-testid="mirror-note">
        Direction words follow the camera image. Your live preview is mirrored like a mirror, but the recordings may not be, so left and right
        can be swapped. Check the demonstration clip first; the direction mappings stay disabled until this is verified.
      </p>
      {!live && <p role="status" className="text-sm">Connect to the backend to load the gesture registry.</p>}
      {live && status === "loading" && <p role="status" className="text-sm">Loading the gesture guide…</p>}
      {live && status === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-sm border border-error p-3 text-sm">
          The gesture guide could not be loaded. <Button onClick={() => loadRegistry(true)}>Try again</Button>
        </div>
      )}
      {registry && SECTIONS.map((category) => {
        const actions = actionsIn(registry, category);
        const missing = notYetSupported(registry, category);
        return (
          <section key={category} aria-labelledby={`sec-${category}`} className="grid gap-3" data-testid={`section-${category}`}>
            <h2 id={`sec-${category}`} className="text-lg font-semibold">{CATEGORY_NAMES[category]}</h2>
            <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,24rem),1fr))] gap-3">
              {actions.map((a) => (
                <li key={a.id} className="grid content-start gap-2 rounded-lg border border-line bg-surface p-3" data-testid={`action-${a.id}`}>
                  <h3 className="text-md font-semibold">{a.name}</h3>
                  <p className="text-sm text-muted">Robot response: {a.response}</p>
                  <ul className="grid gap-2">
                    {a.statics.map((s) => <StaticRow key={s.label} entry={s} tryIt={tryIt} />)}
                    {a.dynamics.map((d) => <DynamicRow key={d.class_id} g={d} tryIt={tryIt} />)}
                    {a.statics.length === 0 && a.dynamics.length === 0 && (
                      <li className="text-sm text-muted">{a.id === "start" ? "Button only." : "No gesture is assigned."}</li>
                    )}
                  </ul>
                </li>
              ))}
              {missing.map((d) => (
                <li key={d.class_id} className="grid content-start gap-2 rounded-lg border border-dashed border-line bg-surface p-3" data-testid={`unsupported-${d.class_id}`}>
                  <h3 className="text-md font-semibold">{d.functional_intent}</h3>
                  <p className="text-sm text-muted">The robot has no such action yet, so this gesture does nothing.</p>
                  <ul><DynamicRow g={d} tryIt={tryIt} /></ul>
                </li>
              ))}
            </ul>
          </section>
        );
      })}
      {registry && (
        <details className="rounded-lg border border-line bg-surface p-3" data-testid="section-experimental">
          <summary className="cursor-pointer text-lg font-semibold"><FlaskConical className="mr-2 inline size-5" aria-hidden />Experimental gestures ({experimental.length})</summary>
          <p className="py-2 text-sm text-muted">Ambiguous, unreliable, duplicated or without a robot meaning. They never control the robot; test them in the Testing Lab.</p>
          <ul className="grid gap-3">{experimental.map((d) => <DynamicRow key={d.class_id} g={d} tryIt={tryIt} />)}</ul>
        </details>
      )}
    </div>
  );
}
