/* One source of truth for what the person should do next in the ASL context. The camera overlay and the ASL panel both
   read this, so they can never disagree. Pure: time and runtime are passed in, nothing is fetched or remembered here.

   The flow a person goes through:  Get ready -> Sign -> Wait -> Result (then a short rest, then ready again). */
import type { AslRuntime } from "../../types/api";
import { aslName } from "./asl";

export const REST_MS = 2500; // after a result the person lowers their hands and rests before the next sign
export const SLOW_FPS = 5;   // below this the model sees too few frames to read a sign reliably

export type Stage = "camera_off" | "switching" | "starting" | "ready" | "signing" | "deciding" | "heard" | "retry" | "error";
export type Tone = "info" | "ok" | "warning" | "error";

export interface Guidance {
  stage: Stage;
  tone: Tone;
  title: string;            // what is happening
  caption: string;          // the same thing in a few words, for the small caption on the camera picture
  instruction: string;      // what to do right now, one short sentence
  help?: string;            // a little more, shown in the panel only
  detail?: string;          // the word and certainty, or the elapsed time
  chip?: string;            // a timer: "12 s" while loading, "Rest 2 s" after a result
  step: number;             // 0 Get ready, 1 Sign, 2 Wait, 3 Result; -1 when no step applies
  busy: boolean;            // the person has to wait: nothing they do now will be used
  restLeftMs: number;       // > 0 while resting after a result
  hint?: string;            // a secondary tip, e.g. the camera loop is slow
  canRetry: boolean;
  technical?: string;       // the raw error, for the details line
}

export const STEPS = ["Get ready", "Sign", "Wait", "Result"] as const;

export interface GuidanceInput {
  running: boolean;               // the camera session is running
  runtime: AslRuntime | null;
  resultAt: number;               // when the newest sign was decided (ms, same clock as `now`); 0 = none yet
  startedAt: number;              // when the engine began starting (ms); 0 = unknown
  now: number;
}

const percent = (value: number | null | undefined) => `${Math.round((value ?? 0) * 100)}%`;

/* Plain words for an engine failure. The raw text stays available as `technical`. */
export function explainError(error: string | null): string {
  const text = error ?? "";
  if (/FileNotFound|site-packages|asl_pretrained/i.test(text)) {
    return "The ASL engine is not installed on this computer. It needs a one-time setup (experiments/asl_pretrained). Then press Try again.";
  }
  if (/network|isolation|sandbox|AppContainer/i.test(text)) {
    return "The secure sandbox could not start, so ASL was not run. Close other copies of Gestro, then press Try again.";
  }
  return "ASL could not start or stopped unexpectedly. Press Try again. If it keeps failing, stop and start the camera.";
}

function rejection(last: NonNullable<AslRuntime["last"]>): Pick<Guidance, "title" | "caption" | "instruction" | "help" | "detail"> {
  const guess = last.top?.[0];
  const best = guess ? `Best guess: ${aslName(guess.id)} (${percent(guess.confidence)})` : undefined;
  switch (last.reason) {
    case "too_short":
      return { title: "That was too short", caption: "Too short. Sign for about a second", instruction: "Sign for about one second, then lower your hands",
        help: "Start with your hand raised in view, make the whole sign, and only then lower it." };
    case "low_confidence":
      return { title: "Not sure about that one", caption: "Not sure. Try again, slower and clearer", instruction: "Try again a little slower and clearer", detail: best,
        help: "Keep your hand and face fully in the picture, in good light, and make the sign once." };
    case "no_usable_landmarks":
      return { title: "I couldn't see your hands", caption: "Can't see your hands. Move into the light", instruction: "Move into the light and keep your hand in view",
        help: "Sit back a little so your hands and face are both in the picture." };
    default:
      return { title: "Not recognised", caption: "Not recognised. Try again", instruction: "Please try that sign again", detail: best };
  }
}

export function deriveAslGuidance({ running, runtime, resultAt, startedAt, now }: GuidanceInput): Guidance {
  const base = { help: undefined, detail: undefined, chip: undefined, hint: undefined, busy: false, restLeftMs: 0, canRetry: false } as const;
  if (!running) {
    return { ...base, stage: "camera_off", tone: "info", step: 0, title: "The camera is off", caption: "Camera is off", instruction: "Press Start camera to begin" };
  }
  if (runtime?.state === "error") {
    return { ...base, stage: "error", tone: "error", step: -1, title: "ASL stopped", caption: "ASL stopped. See the message below", instruction: explainError(runtime.error),
      canRetry: true, technical: runtime.error ?? undefined };
  }
  if (!runtime?.active) {
    return { ...base, stage: "switching", tone: "info", step: 0, busy: true, title: "Switching ASL on", caption: "Switching ASL on…", instruction: "One moment, please" };
  }
  if (runtime.state === "starting") {
    const seconds = startedAt ? Math.max(0, Math.round((now - startedAt) / 1000)) : 0;
    return { ...base, stage: "starting", tone: "info", step: 0, busy: true, title: "Getting ASL ready",
      caption: "Loading the sign model. Please wait", chip: startedAt ? `${seconds} s` : undefined,
      instruction: "Please wait. There is no need to sign yet",
      detail: startedAt ? `Loading the sign model… ${seconds} s` : "Loading the sign model…",
      help: seconds > 25 ? "This is taking a while. The first start after a restart can take up to a minute." : "The first start after a restart can take up to a minute. Keep your hands down meanwhile." };
  }

  const slow = runtime.processing_fps != null && runtime.processing_fps < SLOW_FPS
    ? `Running slowly (${runtime.processing_fps} frames a second). Close other programs or tabs, and sign a little slower.` : undefined;
  const live = { ...base, hint: slow };

  if (runtime.phase === "signing") {
    return { ...live, stage: "signing", tone: "warning", step: 1, title: "Signing…", caption: "Signing… lower your hands to finish", instruction: "Lower your hands when you finish",
      help: "Keep your hand and face in view while you sign." };
  }
  if (runtime.phase === "deciding") {
    return { ...live, stage: "deciding", tone: "info", step: 2, busy: true, title: "Working out the word…", caption: "Working out the word… hands down",
      instruction: "Please wait. Keep your hands down" };
  }

  const last = runtime.last;
  const age = resultAt ? Math.max(0, now - resultAt) : Infinity; // the clock ticks 4 times a second: never negative
  if (last && age < REST_MS) {
    const restLeftMs = Math.max(0, REST_MS - age);
    const chip = `Rest ${Math.ceil(restLeftMs / 1000)} s`;
    if (last.status === "accepted") {
      return { ...live, stage: "heard", tone: "ok", step: 3, restLeftMs, chip, title: "Heard", caption: `Heard: ${aslName(last.id ?? "?")} · ${percent(last.confidence)}`,
        detail: `${aslName(last.id ?? "?")} · ${percent(last.confidence)}`, instruction: "Lower your hands and rest for a moment",
        help: "You can sign the next word when the rest ends." };
    }
    return { ...live, stage: "retry", tone: "warning", step: 3, restLeftMs, chip, ...rejection(last) };
  }

  const previous = last && last.status === "accepted" && last.id ? `Last word: ${aslName(last.id)} (${percent(last.confidence)})` : undefined;
  return { ...live, stage: "ready", tone: "info", step: 0, title: "Ready", caption: "Raise your hand and sign one word", instruction: "Raise your hand and sign one word",
    help: "When you finish, lower your hands so the word can be worked out.", detail: previous };
}
