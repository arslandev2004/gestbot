/* Robot commands: what the robot can do, one card per action, with the gesture that asks for it. */
import { Hand, Play, Search } from "lucide-react";
import { useState } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import type { Tone } from "../../components/ui/StatusBadge";
import {
  CATEGORY_NAMES, loadRegistry, useRegistry, type CatalogueGesture, type Category, type GestureRegistry, type StaticEntry,
} from "../../lib/catalogue";
import { findGesture } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { CardGrid, ClipMedia, DetailDialog, EmptyMedia, GestureCard, HandMedia, Pager, Steps, Toolbar, useClips, usePaged, usePractise } from "../library/kit";

const SECTIONS: Category[] = ["navigation", "robot_movement", "social", "system"];

export function dynamicStatus(g: CatalogueGesture): { tone: Tone; text: string } {
  if (g.robot.state === "approved") return { tone: "ok", text: "Enabled" };
  if (g.robot.state === "proposed") return { tone: "info", text: "Proposed, not enabled" };
  if (g.robot.candidate_action) return { tone: "warning", text: "Held back: needs review" };
  if (g.functional_intent) return { tone: "off", text: "Robot cannot do this yet" };
  return { tone: "off", text: "Experimental" };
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

interface Item {
  id: string; testId: string; name: string; caption: string; response: string; category: Category;
  statics: StaticEntry[]; dynamics: CatalogueGesture[]; unavailable: boolean;
}

function items(registry: GestureRegistry): Item[] {
  return SECTIONS.flatMap((category) => [
    ...actionsIn(registry, category).map((a): Item => ({
      id: a.id, testId: `action-${a.id}`, name: a.name, response: a.response, category, statics: a.statics, dynamics: a.dynamics, unavailable: false,
      caption: a.statics[0] ? (findGesture(a.statics[0].label)?.description ?? a.response) : a.dynamics[0]?.summary
        ?? (a.id === "start" ? "Use the Start button." : "No gesture is assigned yet."),
    })),
    ...notYetSupported(registry, category).map((d): Item => ({
      id: `class-${d.class_id}`, testId: `unsupported-${d.class_id}`, name: d.functional_intent ?? d.functional_name, category, statics: [], dynamics: [d], unavailable: true,
      response: "The robot has no such action yet, so this gesture does nothing.", caption: "The robot has no such action yet.",
    })),
  ]);
}

function Media({ item, ready, large }: { item: Item; ready: (n: number) => boolean | null; large?: boolean }) {
  const hand = item.statics[0], clip = item.dynamics[0];
  if (hand) return <HandMedia label={hand.label} title={large ? `${findGesture(hand.label)?.name ?? hand.label} hand shape` : ""} large={large} />;
  if (clip) return <ClipMedia number={clip.class_id} title={clip.functional_name} ready={ready(clip.class_id)} playKey={`${large ? "modal" : "card"}:cmd:${item.id}`} large={large} />;
  return <EmptyMedia icon={Hand}>No gesture assigned</EmptyMedia>;
}

function CommandDetail({ item, ready, onClose }: { item: Item; ready: (n: number) => boolean | null; onClose: () => void }) {
  const practise = usePractise();
  return (
    <DetailDialog open onClose={onClose} title={item.name} subtitle={CATEGORY_NAMES[item.category]}
      media={<Media item={item} ready={ready} large />}
      more={<>
        <p>Direction words follow the camera image. Your live preview is mirrored, but the recordings may not be, so left and right can be swapped.</p>
        <p>Hand poses control the robot today. Movement gestures are experimental: they never move the robot unless you switch on a test in the Practice Lab, and Stop always works first.</p>
        {item.dynamics.map((d) => <p key={d.class_id}>{d.functional_name}: {dynamicStatus(d).text}. {d.robot.note}</p>)}
      </>}>
      <p>{item.response}</p>
      <ul className="grid gap-2">
        {item.statics.map((s) => {
          const g = findGesture(s.label);
          return (
            <li key={s.label} data-testid={`static-${s.label}`} className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line px-3 py-2">
              <span><strong className="font-medium">{g?.name ?? s.label}</strong><span className="block text-muted">{g?.description}</span></span>
              <Button onClick={() => practise("static_e8", s.label)}><Play aria-hidden /> Practise</Button>
            </li>
          );
        })}
        {item.dynamics.map((d) => (
          <li key={d.class_id} data-testid={`dynamic-${d.class_id}`} className="grid gap-2 rounded-md border border-line px-3 py-2">
            <span className="flex flex-wrap items-center justify-between gap-2">
              <strong className="font-medium">{d.functional_name}</strong>
              <Button onClick={() => practise("dynamic_svm", d.label)}><Play aria-hidden /> Practise</Button>
            </span>
            <Steps items={d.instructions} />
          </li>
        ))}
        {item.statics.length === 0 && item.dynamics.length === 0 && <li className="text-muted">{item.id === "start" ? "Button only." : "No gesture is assigned."}</li>}
      </ul>
    </DetailDialog>
  );
}

export function ControlGuide() {
  const live = useStore(linkStore, isLive);
  const { status, registry } = useRegistry(live);
  const ready = useClips(live);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category | "all">("all");
  const [open, setOpen] = useState<string | null>(null);
  // actions that have a gesture come first; the few without one follow
  const all = registry ? items(registry).sort((a, b) => Number(!a.statics.length && !a.dynamics.length) - Number(!b.statics.length && !b.dynamics.length)) : [];
  const needle = query.trim().toLowerCase();
  const shown = all.filter((i) => (category === "all" || i.category === category) && `${i.name} ${i.caption} ${i.dynamics.map((d) => d.functional_name).join(" ")}`.toLowerCase().includes(needle));
  const paged = usePaged(shown, `${needle}|${category}`);
  const selected = all.find((i) => i.id === open);
  return (
    <div className="grid gap-5">
      {!live && <EmptyState icon={Search} title="Not connected">Connect to the backend to load the robot commands.</EmptyState>}
      {live && status === "loading" && <p role="status" className="text-sm">Loading the gesture guide…</p>}
      {live && status === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-md border border-error p-3 text-sm">
          The gesture guide could not be loaded. <Button onClick={() => loadRegistry(true)}>Try again</Button>
        </div>
      )}
      {registry && (
        <>
          <Toolbar query={query} onQuery={setQuery} label="Search robot commands" value={category} onFilter={(id) => setCategory(id as Category | "all")}
            filters={[{ id: "all", label: "All" }, ...SECTIONS.map((id) => ({ id, label: CATEGORY_NAMES[id] }))]}
            count={shown.length ? `${paged.first}–${paged.last} of ${shown.length}` : `0 of ${all.length}`}
            note="Package Delivery has its own gesture set; see the guide on that page." />
          {shown.length === 0 ? (
            <EmptyState icon={Search} title="No command matches" action={<Button onClick={() => { setQuery(""); setCategory("all"); }}>Clear filters</Button>}>
              Try another word, or clear the filters.
            </EmptyState>
          ) : (
            <CardGrid>
              {paged.slice.map((i) => (
                <GestureCard key={i.id} testId={i.testId} title={i.name} caption={i.caption} onOpen={() => setOpen(i.id)} media={<Media item={i} ready={ready} />} />
              ))}
            </CardGrid>
          )}
          <Pager page={paged.page} pages={paged.pages} go={paged.go} />
        </>
      )}
      {selected && <CommandDetail item={selected} ready={ready} onClose={() => setOpen(null)} />}
    </div>
  );
}
