/* Gesture Library: every gesture Gestro knows, in one place, grouped the way a learner thinks about them. */
import { ExternalLink, Play, Search } from "lucide-react";
import { ASL_HOWTO, aslWords, type AslWord } from "../academy/asl";
import { ASL_CANDIDATES } from "../academy/aslVocabulary";
import { Tabs } from "../../components/ui/Tabs";
import { useSearchParams } from "react-router";
import { useState } from "react";
import { ControlGuide } from "../guide/ControlGuide";
import { DynamicGuide } from "../guide/DynamicGuide";
import { StaticGuide } from "../guide/GuidePage";
import { findAsl } from "../imitation/registry";
import { Button, ButtonLink } from "../../components/ui/Button";
import { buttonClass } from "../../components/ui/buttonClass";
import { EmptyState } from "../../components/ui/EmptyState";
import { CardGrid, DetailDialog, GestureCard, Pager, SignTile, Toolbar, usePaged } from "./kit";

const GROUPS = [
  { id: "all", label: "All", test: () => true },
  { id: "start", label: "Starter signs", test: (w: AslWord) => w.candidate },
  { id: "a-e", label: "A–E", test: (w: AslWord) => /^[a-e]/i.test(w.name) },
  { id: "f-j", label: "F–J", test: (w: AslWord) => /^[f-j]/i.test(w.name) },
  { id: "k-o", label: "K–O", test: (w: AslWord) => /^[k-o]/i.test(w.name) },
  { id: "p-t", label: "P–T", test: (w: AslWord) => /^[p-t]/i.test(w.name) },
  { id: "u-z", label: "U–Z", test: (w: AslWord) => /^[u-z]/i.test(w.name) },
];

function SignDetail({ word, onClose }: { word: AslWord; onClose: () => void }) {
  return (
    <DetailDialog open onClose={onClose} title={word.name} subtitle="ASL sign"
      media={<SignTile letter={word.name.charAt(0).toUpperCase()} caption="Video lesson online" />}
      actions={<>
        <a className={buttonClass("primary")} href={word.lifeprint} target="_blank" rel="noreferrer"><ExternalLink aria-hidden /> Lifeprint</a>
        <a className={buttonClass("secondary")} href={word.savvy} target="_blank" rel="noreferrer"><ExternalLink aria-hidden /> Signing Savvy</a>
        <ButtonLink to="/studio/signs"><Play aria-hidden /> Practise</ButtonLink>
      </>}
      more={<>
        <p>The video lessons are on other websites and need an internet connection. No sign videos are stored in this project.</p>
        {findAsl(word.id) && <p>The humanoid can show a simplified version of this sign.</p>}
      </>}>
      <p>{ASL_HOWTO[word.id] ?? "Watch the video lesson to see how it is signed."}</p>
    </DetailDialog>
  );
}

function AslVocabulary() {
  const [query, setQuery] = useState("");
  const [group, setGroup] = useState("all");
  const [open, setOpen] = useState<string | null>(null);
  const q = query.trim().toLowerCase();
  const test = (GROUPS.find((g) => g.id === group) ?? GROUPS[0] as (typeof GROUPS)[number]).test;
  const all = aslWords();
  const words = all.filter((w) => test(w) && (!q || w.name.toLowerCase().includes(q) || w.id.toLowerCase().includes(q)));
  const paged = usePaged(words, `${q}|${group}`);
  const selected = all.find((w) => w.id === open);
  return (
    <div className="grid gap-5">
      <Toolbar query={query} onQuery={setQuery} label="Search signs" filters={GROUPS} value={group} onFilter={setGroup}
        count={words.length ? `${paged.first}–${paged.last} of ${words.length}` : `0 of ${all.length}`}
        note="Video lessons open on Lifeprint and Signing Savvy (internet needed)." />
      {words.length === 0 ? (
        <EmptyState icon={Search} title="No sign matches" action={<Button onClick={() => { setQuery(""); setGroup("all"); }}>Clear filters</Button>}>
          Try another word, or clear the filters.
        </EmptyState>
      ) : (
        <CardGrid>
          {paged.slice.map((w) => (
            <GestureCard key={w.id} testId={`sign-${w.id}`} title={ASL_CANDIDATES[w.id] ?? w.name} caption={ASL_HOWTO[w.id] ?? "Watch the video lesson to see how it is signed."}
              onOpen={() => setOpen(w.id)} media={<SignTile letter={w.name.charAt(0).toUpperCase()} caption="Video lesson online" />} />
          ))}
        </CardGrid>
      )}
      <Pager page={paged.page} pages={paged.pages} go={paged.go} />
      {selected && <SignDetail word={selected} onClose={() => setOpen(null)} />}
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
