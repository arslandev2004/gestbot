/* Hand movements: the 27 recorded movement gestures, one card each, from the backend catalogue. */
import { Play, Search } from "lucide-react";
import { useState } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import {
  CATEGORY_NAMES, MAPPING_NAMES, filterGestures, loadCatalogue, useCatalogue,
  type CatalogueGesture, type Category,
} from "../../lib/catalogue";
import { DYNAMIC_SOURCE } from "../../lib/dynamicClasses";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { CardGrid, ClipMedia, DetailDialog, GestureCard, Pager, Steps, Toolbar, useClips, usePaged, usePractise } from "../library/kit";
import { MotionDiagram } from "./MotionDiagram";

/* The learn-it view of one gesture; the Model test reuses it. */
export function GestureLearn({ gesture, compact = false }: { gesture: CatalogueGesture; compact?: boolean }) {
  return (
    <div className="grid gap-3" data-testid="gesture-learn">
      <MotionDiagram motion={gesture.motion} name={gesture.name} />
      <p className="text-sm">{gesture.summary}</p>
      <ol className="grid list-decimal gap-1 pl-5 text-sm">{gesture.instructions.map((s) => <li key={s}>{s}</li>)}</ol>
      {!compact && (
        <dl className="grid gap-2 text-sm sm:grid-cols-2">
          <div><dt className="text-xs text-muted">Starting hand position</dt><dd>{gesture.starting_position}</dd></div>
          <div><dt className="text-xs text-muted">Hand orientation</dt><dd>{gesture.orientation}</dd></div>
          <div><dt className="text-xs text-muted">What it represents</dt><dd>{gesture.robot_meaning}</dd></div>
          <div><dt className="text-xs text-muted">Robot response</dt>
            <dd data-testid="robot-state">{MAPPING_NAMES[gesture.robot.state]}{gesture.robot.action ? `: ${gesture.robot.action}` : ""}. {gesture.robot.note}</dd></div>
        </dl>
      )}
    </div>
  );
}

const FILTERS = [{ id: "all", label: "All" }, ...Object.entries(CATEGORY_NAMES).map(([id, label]) => ({ id, label }))];

function MovementDetail({ gesture, ready, onClose }: { gesture: CatalogueGesture; ready: boolean | null; onClose: () => void }) {
  const practise = usePractise();
  const r = gesture.reliability;
  return (
    <DetailDialog open onClose={onClose} title={gesture.functional_name} subtitle={`Hand movement · ${CATEGORY_NAMES[gesture.category]}`}
      media={<ClipMedia number={gesture.class_id} title={gesture.functional_name} ready={ready} playKey={`modal:${gesture.class_id}`} large />}
      actions={<Button variant="primary" onClick={() => practise("dynamic_svm", gesture.label)}><Play aria-hidden /> Practise</Button>}
      more={<>
        <p>Recorded as the gesture "{gesture.name}" (class {String(gesture.class_id).padStart(2, "0")}). The name is a provisional project label, not an official dataset name.</p>
        <p data-testid="robot-state">{MAPPING_NAMES[gesture.robot.state]}{gesture.robot.action ? `: ${gesture.robot.action}` : ""}. {gesture.robot.note}</p>
        <p data-testid="reliability-text">
          In cross-validation on training data the model chose this class for {Math.round(r.cv_recall * 100)}% of its recordings, and
          {" "}{Math.round(r.cv_accepted_share * 100)}% were confident enough to be accepted. This is not live accuracy.
          {r.accepted_wrong > 0 ? ` It was accepted wrongly ${r.accepted_wrong} time${r.accepted_wrong > 1 ? "s" : ""}.` : ""}
        </p>
        {gesture.limitations.length > 0 && <ul className="list-disc pl-5">{gesture.limitations.map((l) => <li key={l}>{l}</li>)}</ul>}
        <p>Direction words follow the camera image, which may be mirrored compared with your preview.</p>
        <p>{DYNAMIC_SOURCE} The recordings show study participants and stay on this computer.</p>
      </>}>
      <p>{gesture.summary}</p>
      <Steps items={gesture.instructions} />
    </DetailDialog>
  );
}

/* The 27 movements, from the backend catalogue: search, category chips, a page of eight cards at a time. */
export function DynamicGuide() {
  const live = useStore(linkStore, isLive);
  const { status, catalogue } = useCatalogue(live);
  const ready = useClips(live);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category | "all">("all");
  const [open, setOpen] = useState<number | null>(null);
  const shown = filterGestures(catalogue?.gestures ?? [], query, category, "all");
  const paged = usePaged(shown, `${query.trim().toLowerCase()}|${category}`);
  const selected = catalogue?.gestures.find((g) => g.class_id === open);
  return (
    <div className="grid gap-5">
      {!live && <EmptyState icon={Search} title="Not connected">Connect to the backend to load the movement gestures and their demonstrations.</EmptyState>}
      {live && status === "loading" && <p role="status" className="text-sm">Loading the gesture catalogue…</p>}
      {live && status === "error" && (
        <div role="alert" className="flex flex-wrap items-center gap-3 rounded-md border border-error p-3 text-sm">
          The gesture catalogue could not be loaded. <Button onClick={() => loadCatalogue(true)}>Try again</Button>
        </div>
      )}
      {catalogue && (
        <>
          <Toolbar query={query} onQuery={setQuery} label="Search movements" filters={FILTERS} value={category} onFilter={(id) => setCategory(id as Category | "all")}
            count={shown.length ? `${paged.first}–${paged.last} of ${shown.length}` : `0 of ${catalogue.gestures.length}`}
            note="Movement gestures are experimental and off by default." />
          {shown.length === 0 ? (
            <EmptyState icon={Search} title="No gesture matches" action={<Button onClick={() => { setQuery(""); setCategory("all"); }}>Clear filters</Button>}>
              Try another name, or clear the filters.
            </EmptyState>
          ) : (
            <CardGrid>
              {paged.slice.map((g) => (
                <GestureCard key={g.label} testId={`dynamic-guide-${g.class_id}`} title={g.functional_name} caption={g.summary} onOpen={() => setOpen(g.class_id)}
                  media={<ClipMedia number={g.class_id} title={g.functional_name} ready={ready(g.class_id)} playKey={`card:${g.class_id}`} />} />
              ))}
            </CardGrid>
          )}
          <Pager page={paged.page} pages={paged.pages} go={paged.go} />
        </>
      )}
      {selected && <MovementDetail gesture={selected} ready={ready(selected.class_id)} onClose={() => setOpen(null)} />}
    </div>
  );
}
