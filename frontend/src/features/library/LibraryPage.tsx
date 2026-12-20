/* Gesture Library: every gesture Gestro knows, in one place, grouped the way a learner thinks about them. */
import { aslWords } from "../academy/asl";
import { ASL_CANDIDATES } from "../academy/aslVocabulary";
import { Tabs } from "../../components/ui/Tabs";
import { useSearchParams } from "react-router";
import { useState } from "react";
import { ControlGuide } from "../guide/ControlGuide";
import { DynamicGuide } from "../guide/DynamicGuide";
import { StaticGuide } from "../guide/GuidePage";
import { findAsl } from "../imitation/registry";
import { ASL_HOWTO } from "../academy/asl";

function AslVocabulary() {
  const [query, setQuery] = useState("");
  const q = query.trim().toLowerCase();
  const words = aslWords().filter((w) => !q || w.name.toLowerCase().includes(q) || w.id.toLowerCase().includes(q));
  return (
    <div className="grid gap-4">
      <p className="max-w-2xl text-muted">The 250 signs the sign-recognition model knows. The first fifteen are the ones tried first. Each links to a video lesson on the Lifeprint and Signing Savvy websites (internet needed).</p>
      <label className="grid max-w-md gap-1 text-sm font-medium">Search signs
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} className="min-h-11 rounded-sm border border-edge bg-surface px-3 text-base font-normal" />
      </label>
      <p role="status" className="text-sm text-muted">{words.length} of 250 shown</p>
      <ul className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,15rem),1fr))] gap-3">
        {words.slice(0, q ? 250 : 60).map((w) => (
          <li key={w.id} className="grid content-start gap-1 rounded-lg border border-line bg-surface p-3 text-sm">
            <strong className="text-md">{ASL_CANDIDATES[w.id] ?? w.name}</strong>
            <span className="text-muted">{ASL_HOWTO[w.id] ?? "Watch the video lesson."}</span>
            {findAsl(w.id) && <span className="text-xs text-muted">The humanoid can show a simplified version.</span>}
            <span className="mt-1 flex gap-3 text-xs"><a className="underline" href={w.lifeprint} target="_blank" rel="noreferrer">Lifeprint</a>
              <a className="underline" href={w.savvy} target="_blank" rel="noreferrer">Signing Savvy</a></span>
          </li>
        ))}
      </ul>
      {!q && <p className="text-xs text-muted">Showing 60 of 250. Search to find any sign.</p>}
    </div>
  );
}

const SECTIONS = ["poses", "movements", "asl", "commands"] as const;

export function Component() {
  const [params, setParams] = useSearchParams();
  const section = SECTIONS.find((s) => s === params.get("section")) ?? "poses";
  return (
    <Tabs label="Gesture type" value={section} onChange={(next) => setParams({ section: next }, { replace: true })} tabs={[
      { id: "poses", label: "Hand poses", content: <StaticGuide /> },
      { id: "movements", label: "Hand movements", content: <DynamicGuide /> },
      { id: "asl", label: "ASL vocabulary", content: <AslVocabulary /> },
      { id: "commands", label: "Robot commands", content: <ControlGuide /> },
    ]} />
  );
}
