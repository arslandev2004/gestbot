import { Search } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { HandDrawing } from "../../components/hand/HandDrawing";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { Tabs } from "../../components/ui/Tabs";
import { ALL_GESTURES, type Category } from "../../lib/gestures";
import { ControlGuide } from "./ControlGuide";
import { DynamicGuide } from "./DynamicGuide";

const FILTERS: (Category | "All")[] = ["All", "Safety", "Movement", "Emotion", "Function", "No command"];

export function StaticGuide() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<Category | "All">("All");
  const needle = query.trim().toLowerCase();
  const shown = ALL_GESTURES.filter((g) => (category === "All" || g.category === category)
    && `${g.name} ${g.label} ${g.action}`.toLowerCase().includes(needle));
  return (
    <>
      <p className="text-muted">
        The 19 labels the model knows. The drawings are simple original placeholders, not reference poses, and
        no dataset photographs are used. Actions may change after live testing.
      </p>
      <div className="grid gap-3">
        <label className="grid max-w-md gap-1 text-sm font-medium">Search gestures or actions
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)}
            className="min-h-11 w-full rounded-sm border border-edge bg-surface px-3 text-base font-normal" />
        </label>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Category">
          {FILTERS.map((f) => (
            <Button key={f} aria-pressed={category === f} onClick={() => setCategory(f)}>{f}</Button>
          ))}
        </div>
        <p role="status" className="text-sm text-muted">{shown.length} of {ALL_GESTURES.length} shown</p>
      </div>
      {shown.length === 0 ? (
        <EmptyState icon={Search} title="Nothing matches"
          action={<Button onClick={() => { setQuery(""); setCategory("All"); }}>Clear filters</Button>}>
          Try another word or category.
        </EmptyState>
      ) : (
        <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,13rem),1fr))] gap-4">
          {shown.map((g) => (
            <li key={g.label} className="grid">
              <Link to={`/library/${g.label}`}
                className="grid content-start gap-1 rounded-lg border border-line bg-surface p-4 hover:border-edge">
                <HandDrawing label={g.label} title="" className="h-32 w-full" />
                <h2 className="text-md">{g.name}</h2>
                <span className="text-sm text-muted">{g.category}</span>
                <span className="text-sm font-medium">{g.action}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export function Component() {
  return (
    <Tabs label="Gesture type" tabs={[
      { id: "control", label: "Robot commands", content: <ControlGuide /> },
      { id: "static", label: "Static gestures (E8)", content: <StaticGuide /> },
      { id: "dynamic", label: "All 27 dynamic classes", content: <DynamicGuide /> },
    ]} />
  );
}
