/* ASL in Gestro: the engine runs only while this activity context is switched on (its own sandboxed worker). */
import { apiBase } from "../../lib/backend/client";
import { ASL_CANDIDATES, ASL_VOCABULARY } from "./aslVocabulary";

/* Live ASL recognition inside Gestro stays OFF until a person has tested the pretrained model at a webcam
   (experiments/asl_pretrained, results/attempts.csv). It is only ever on while a person has pressed the switch. */
export const ASL_LIVE = true;
export const ASL_TEST_COMMAND = ".\\.venv\\Scripts\\python.exe asl_app.py guided";

export async function setAsl(on: boolean): Promise<void> {
  try { await fetch(`${apiBase()}/api/v1/asl/${on ? "activate" : "deactivate"}`, { method: "POST" }); } catch { /* no backend */ }
}

/* Tells the engine which word is being checked (or none) and asks it to save landmark NUMBERS of each sign (never
   images) under results/asl_segments, so a wrong result can be analysed offline. */
export async function setAslTarget(word: string | null): Promise<void> {
  try {
    await fetch(`${apiBase()}/api/v1/asl/target`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ word, record: true }) });
  } catch { /* no backend */ }
}

export interface AslWord { id: string; name: string; candidate: boolean; lifeprint: string; savvy: string }
export const aslName = (id: string) => ASL_CANDIDATES[id] ?? id.replace(/([a-z])([A-Z])/g, "$1 $2");

export function aslWords(): AslWord[] {
  const words = ASL_VOCABULARY.map((id) => ({ id, name: aslName(id), candidate: id in ASL_CANDIDATES,
    lifeprint: `https://www.lifeprint.com/asl101/pages-signs/${id[0]?.toLowerCase()}/${id.toLowerCase()}.htm`,
    savvy: `https://www.signingsavvy.com/search/${encodeURIComponent(id)}` }));
  return [...words.filter((w) => w.candidate), ...words.filter((w) => !w.candidate)];
}

/* How to sign each priority word: ONLY what the Lifeprint page itself says in text (read 2026-12-19). Where the page has
   no description, that is said instead of inventing one. */
export const ASL_HOWTO: Record<string, string> = {
  hello: "Lifeprint's text only says to wave hello with a side-to-side movement. Watch the video for the full sign.",
  bye: "Lifeprint (goodbye page): wave with a bending of the large knuckles or at the wrist.",
  thankyou: "Flat hand, fingertips near your lips, move the hand forward and a bit down toward the person. Smile.",
  please: "Flat hand on the centre of your chest, moving in a circle a few times (left, down, right, back up).",
  yes: "An S hand (fist) raised and lowered at the wrist, like a head nodding.",
  no: "Lifeprint gives no handshape in text: watch the video. It is a firm single motion or a double motion.",
  water: "Make a W with your hand (three fingers up, thumb holds the little finger) and touch the index finger to your mouth twice.",
  food: "Lifeprint has no written description (pictures only): watch the video.",
  wait: "Hold your hands up and a bit off to the side and wiggle the fingers.",
  happy: "Flat hands, palms toward you, circle forward, down, back and up against your chest, repeated. Show it on your face.",
};
