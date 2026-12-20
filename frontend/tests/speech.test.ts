/* The humanoid speaks what it recognised; newest wins, off means silent, STOP silences. */
import { afterEach, describe, expect, it, vi } from "vitest";
import { silence, speak, speakStore } from "../src/features/imitation/speech";

function install(busy = false) {
  const spoken: string[] = [];
  const synth = { speaking: busy, pending: false, paused: false, resume: vi.fn(), speak: vi.fn((u: { text: string }) => spoken.push(u.text)), cancel: vi.fn(), getVoices: () => [
    { lang: "en-GB", localService: false, name: "online" }, { lang: "en-US", localService: true, name: "local" }] };
  vi.stubGlobal("speechSynthesis", synth);
  Object.defineProperty(window, "speechSynthesis", { value: synth, configurable: true });
  vi.stubGlobal("SpeechSynthesisUtterance", class { voice: unknown = null; rate = 1; constructor(public text: string) {} });
  return { spoken, synth };
}
afterEach(() => { vi.unstubAllGlobals(); speakStore.set(true); });

describe("speech", () => {
  it("says the gesture name with a voice that runs on this computer, cancelling the previous one", () => {
    const { spoken, synth } = install(true);
    speak("Fist");
    expect(spoken).toEqual(["Fist"]);
    expect(synth.cancel).toHaveBeenCalled();
    const utterance = synth.speak.mock.calls[0]?.[0] as unknown as { voice: { name: string } };
    expect(utterance.voice.name).toBe("local");
  });
  it("says a gesture once: the same word again straight away is not repeated, a new word is", () => {
    const { spoken } = install();
    silence();
    speak("Hello");
    speak("Hello");
    speak("Bye");
    expect(spoken).toEqual(["Hello", "Bye"]);
  });
  it("is silent when switched off, and silence() cancels", () => {
    const { spoken, synth } = install();
    speakStore.set(false);
    speak("Palm");
    expect(spoken).toEqual([]);
    silence();
    expect(synth.cancel).toHaveBeenCalled();
  });
});
