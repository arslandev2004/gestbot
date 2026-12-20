/* Hand poses: the 19 shapes the pose model knows (plus the two pointing directions), one card each. */
import { Search, Play } from "lucide-react";
import { useState } from "react";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { ALL_GESTURES, COMMAND_NAMES, GESTURES, gestureName, SAFETY_STOP, type Category, type Gesture } from "../../lib/gestures";
import { DELIVERY_MAPPING } from "../../lib/delivery";
import { CardGrid, DetailDialog, GestureCard, HandMedia, Pager, Toolbar, usePaged, usePractise } from "../library/kit";

const FILTERS = ["All", "Safety", "Movement", "Emotion", "Function", "No command"].map((id) => ({ id, label: id }));
const VIEWS = { palm: "Palm towards the camera", back: "Back of the hand towards the camera", either: "Either side" };
const MODEL_LABELS = new Set(GESTURES.map((g) => g.label));

function PoseDetail({ gesture, onClose }: { gesture: Gesture; onClose: () => void }) {
  const practise = usePractise();
  const delivery = DELIVERY_MAPPING[gesture.label];
  return (
    <DetailDialog open onClose={onClose} title={gesture.name} subtitle="Hand pose"
      media={<HandMedia label={gesture.label} title={`${gesture.name} hand shape`} large />}
      actions={MODEL_LABELS.has(gesture.label) ? <Button variant="primary" onClick={() => practise("static_e8", gesture.label)}><Play aria-hidden /> Practise</Button> : undefined}
      more={<>
        <p>This drawing shows the hand shape; it is not a photograph.</p>
        {gesture.note && <p>{gesture.note}</p>}
        {gesture.confusedWith && <p>Can be mistaken for: {gestureName(gesture.confusedWith)}.</p>}
        {gesture.command === "stop" && <p>{SAFETY_STOP.has(gesture.label) && "One accepted frame stops the robot. "}Only the Resume button releases a stop.</p>}
        {MODEL_LABELS.has(gesture.label) ? <p>Model label: {gesture.label}</p> : <p>Direction is read from the hand's landmarks, not from the pose model.</p>}
      </>}>
      <p>{gesture.description}</p>
      <dl className="grid gap-1.5">
        <div className="flex gap-2"><dt className="w-28 shrink-0 text-muted">Show</dt><dd>{VIEWS[gesture.view]}</dd></div>
        <div className="flex gap-2"><dt className="w-28 shrink-0 text-muted">Standard mode</dt><dd>{gesture.action}</dd></div>
        <div className="flex gap-2"><dt className="w-28 shrink-0 text-muted">Package Delivery</dt><dd>{delivery ? COMMAND_NAMES[delivery] : "Not used"}</dd></div>
      </dl>
    </DetailDialog>
  );
}

export function StaticGuide() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category | "All">("All");
  const [open, setOpen] = useState<string | null>(null);
  const needle = query.trim().toLowerCase();
  const shown = ALL_GESTURES.filter((g) => (category === "All" || g.category === category)
    && `${g.name} ${g.label} ${g.action} ${g.description}`.toLowerCase().includes(needle));
  const paged = usePaged(shown, `${needle}|${category}`);
  const selected = ALL_GESTURES.find((g) => g.label === open);
  return (
    <div className="grid gap-5">
      <Toolbar query={query} onQuery={setQuery} label="Search hand poses" filters={FILTERS} value={category} onFilter={(id) => setCategory(id as Category | "All")}
        count={shown.length ? `${paged.first}–${paged.last} of ${shown.length}` : "0 poses"} note="Hand shapes are drawings, not photographs." />
      {shown.length === 0 ? (
        <EmptyState icon={Search} title="Nothing matches" action={<Button onClick={() => { setQuery(""); setCategory("All"); }}>Clear filters</Button>}>
          Try another word or category.
        </EmptyState>
      ) : (
        <CardGrid>
          {paged.slice.map((g) => (
            <GestureCard key={g.label} testId={`pose-${g.label}`} title={g.name} caption={g.description} onOpen={() => setOpen(g.label)}
              media={<HandMedia label={g.label} title="" />} />
          ))}
        </CardGrid>
      )}
      <Pager page={paged.page} pages={paged.pages} go={paged.go} />
      {selected && <PoseDetail gesture={selected} onClose={() => setOpen(null)} />}
    </div>
  );
}
