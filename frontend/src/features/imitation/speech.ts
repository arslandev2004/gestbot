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

export function speak(text: string): void {
  if (!supported() || !speakStore.get() || !text) return;
  const synth = window.speechSynthesis;
  synth.cancel(); // the newest gesture wins; never a queue of old words
  const utterance = new SpeechSynthesisUtterance(text);
  const voices = synth.getVoices().filter((v) => v.lang.toLowerCase().startsWith("en"));
  utterance.voice = voices.find((v) => v.localService) ?? voices[0] ?? null;
  utterance.rate = 1;
  synth.speak(utterance);
}

export function silence(): void {
  if (supported()) window.speechSynthesis.cancel();
}
