/* The humanoid says what it recognised, with the browser's own speech synthesis (no network service of ours). A voice
   that runs on this computer is preferred; the browser may still use an online voice if that is all it has.
   Off switch is remembered. STOP silences it. */
import { createStore } from "../../lib/stores/createStore";

const KEY = "gestro.speak";
const supported = () => typeof window !== "undefined" && "speechSynthesis" in window;
const load = (): boolean => { try { return localStorage.getItem(KEY) !== "off"; } catch { return true; } };

export const speakStore = createStore<boolean>(load());
speakStore.subscribe(() => { try { localStorage.setItem(KEY, speakStore.get() ? "on" : "off"); } catch { /* private mode */ } });
export const canSpeak = supported;

const REPEAT_MS = 1500; // the same word again this soon is the same gesture, not a new one: said once
let lastSpoken: { text: string; at: number } | null = null;

export function speak(text: string): void {
  if (!supported() || !speakStore.get() || !text) return;
  const now = Date.now();
  if (lastSpoken && lastSpoken.text === text && now - lastSpoken.at < REPEAT_MS) return;
  lastSpoken = { text, at: now };
  const synth = window.speechSynthesis;
  if (synth.speaking || synth.pending) synth.cancel(); // the newest gesture wins; never a queue of old words
  if (synth.paused) synth.resume(); // some browsers stay paused after a cancel
  const utterance = new SpeechSynthesisUtterance(text);
  const voices = synth.getVoices().filter((v) => v.lang.toLowerCase().startsWith("en"));
  utterance.voice = voices.find((v) => v.localService) ?? voices[0] ?? null;
  utterance.rate = 1;
  synth.speak(utterance);
}

export function silence(): void {
  lastSpoken = null;
  if (supported()) window.speechSynthesis.cancel();
}
