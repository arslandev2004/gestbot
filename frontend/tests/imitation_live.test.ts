/* The live controller, fed with made-up model results. This proves what happens with a result, not that the
   models recognise anything: no camera and no model is involved. */
import { describe, expect, it } from "vitest";
import { LiveImitation, RELEASE_MS, REPEAT_MS, STABLE_MS } from "../src/features/imitation/live";
import type { DynamicRecognition, Prediction } from "../src/types/api";

const p = (label: string | null, status: Prediction["status"] = "recognized", score = 0.95): Prediction => ({
  prediction_id: "x", timestamp: "", status, label, score: label ? score : null, handedness: null, hand_id: 0,
  accepted: status === "recognized", rejection_reason: null });
const NO_HAND = p(null, "no_hand");

function rig() {
  const c = new LiveImitation();
  let now = 1000, seq = 0;
  const dynamic = (label: string | null, o: Partial<DynamicRecognition> = {}) => ({ state: "accepted", label,
    confidence: 0.9, result_seq: seq, age_s: 0, ...o }) as DynamicRecognition;
  c.onDynamic(dynamic(null, { state: "idle" }), now); // baseline
  let hands = [NO_HAND];
  const run = (ms: number, show: Prediction[] = hands) => {
    hands = show;
    let view = c.tick(now);
    for (let t = 0; t < ms; t += 100) {
      now += 100;
      c.onPredictions(hands, now);
      view = c.tick(now);
    }
    return view;
  };
  const move = (label: string, o: Partial<DynamicRecognition> = {}) => {
    seq += 1;
    c.onDynamic(dynamic(label, o), now);
    return c.tick(now);
  };
  return { c, run, move, again: () => { c.onDynamic(dynamic("class_03"), now); return c.tick(now); }, silent: (ms: number) => c.tick(now += ms) };
}

describe("static imitation", () => {
  it("holds a stable pose without restarting it, and rests when the hand leaves", () => {
    const r = rig();
    expect(r.run(STABLE_MS - 100, [p("like")]).shown).toBeNull();
    const first = r.run(400);
    expect(first).toMatchObject({ status: "copying", shown: { id: "like", source: "static", confidence: 0.95 } });
    expect(r.run(5000).serial).toBe(first.serial);
    expect(r.run(RELEASE_MS - 200, [NO_HAND]).shown?.id).toBe("like"); // a short dropout changes nothing
    expect(r.run(400).shown).toBeNull();
  });

  it.each([["no_gesture", p("no_gesture", "no_gesture"), "neutral"], ["a weak score", p("like", "uncertain", 0.4), "uncertain"]])(
    "treats %s as nothing to copy", (_, prediction, status) => {
      const r = rig();
      expect(r.run(1500, [prediction])).toMatchObject({ shown: null, status });
    });

  it("copies neither of two different hands", () => {
    const r = rig();
    expect(r.run(1500, [p("like"), p("fist")])).toMatchObject({ shown: null, status: "conflict" });
    expect(r.run(600, [p("fist"), p("fist")]).shown?.id).toBe("fist");
  });

  it("goes to rest when results stop arriving", () => {
    const r = rig();
    r.run(600, [p("ok")]);
    r.silent(2000);
    expect(r.silent(700).shown).toBeNull();
  });
});

describe("dynamic imitation", () => {
  it("plays an accepted movement once, then returns to rest", () => {
    const r = rig();
    const started = r.move("class_03");
    expect(started).toMatchObject({ status: "playing", shown: { id: "class_03", source: "dynamic", confidence: 0.9 } });
    expect(r.again().serial).toBe(started.serial); // the same result_seq sent again
    expect(r.run(3000, [NO_HAND]).shown).toBeNull();
  });

  it("drops other results while playing, and a repeat of a held pose", () => {
    const r = rig();
    const { serial } = r.move("class_03");
    expect(r.move("class_07").serial).toBe(serial);
    r.run(2500, [p("fist", "uncertain", 0.3)]); // the hand stays in view
    expect(r.move("class_03").shown).toBeNull();
    r.run(REPEAT_MS + 100);
    expect(r.move("class_03").shown?.id).toBe("class_03");
  });

  it("counts the same movement again once the hand has left", () => {
    const r = rig();
    r.move("class_03");
    r.run(2500, [NO_HAND]);
    expect(r.move("class_03").status).toBe("playing");
  });

  it("ignores what is stale, rejected or from before the page opened", () => {
    const r = rig();
    expect(r.move("class_03", { age_s: 3 }).shown).toBeNull();
    expect(r.move("class_03", { state: "low_confidence" })).toMatchObject({ shown: null, status: "uncertain" });
    const late = new LiveImitation();
    late.onDynamic({ state: "accepted", label: "class_03", confidence: 1, result_seq: 9, age_s: 0 } as DynamicRecognition, 0);
    expect(late.tick(0).shown).toBeNull();
  });

  it("names a class it cannot animate instead of acting it out", () => {
    const r = rig();
    const view = r.move("class_20");
    expect(view).toMatchObject({ shown: null, status: "unsupported" });
    expect(view.detail).toContain("class_20");
  });

  it("does not replay a hold the pose already shows", () => {
    const r = rig();
    const { serial } = r.run(600, [p("like")]);
    expect(r.move("class_24").serial).toBe(serial);
  });

  it("lets a newly opened hand interrupt, but not the open hand a swipe was made with", () => {
    const swipe = rig();
    swipe.run(600, [p("palm")]);
    swipe.move("class_01");
    expect(swipe.run(800).shown?.id).toBe("class_01");
    const other = rig();
    other.run(600, [p("fist")]);
    other.move("class_13");
    expect(other.run(300, [p("stop")]).shown?.source).toBe("dynamic"); // not yet steady
    expect(other.run(500, [p("stop")]).shown).toMatchObject({ id: "stop", source: "static" });
  });

  it("is not cut short by a palm, which a swipe produces on its way", () => {
    const r = rig();
    r.run(600, [p("fist")]);
    r.move("class_13");
    expect(r.run(1500, [p("palm")]).shown?.id).toBe("class_13");
  });
});

describe("mode", () => {
  it("static mode ignores movements, movements mode ignores poses", () => {
    const a = rig();
    a.c.setMode("static");
    expect(a.move("class_03").shown).toBeNull();
    expect(a.run(600, [p("like")]).shown?.id).toBe("like");
    const b = rig();
    b.c.setMode("dynamic");
    expect(b.run(1000, [p("like")]).shown).toBeNull();
    expect(b.move("class_03").shown?.id).toBe("class_03");
  });
});

describe("coaching", () => {
  it("shows the backend's advice instead of staying silent", () => {
    const r = rig();
    r.c.onDynamic({ state: "idle", label: null, result_seq: 0, coach: { code: "too_fast", message: "Too fast: slow down" } } as unknown as DynamicRecognition, 0);
    expect(r.run(300)).toMatchObject({ status: "uncertain", detail: "Too fast: slow down" });
    r.c.setMode("static");
    expect(r.run(300).detail).not.toContain("Too fast");
  });
});

describe("capture quality", () => {
  it("says so when the camera loop is too slow, and stops saying so when it recovers", () => {
    const r = rig();
    r.c.onDynamic({ state: "idle", label: null, result_seq: 0, capture_quality: { fps: 3.5, ok: false } } as unknown as DynamicRecognition, 0);
    const view = r.run(300);
    expect(view.status).toBe("slow");
    expect(view.detail).toContain("3.5");
    r.c.onDynamic({ state: "idle", label: null, result_seq: 0, capture_quality: { fps: 14, ok: true } } as unknown as DynamicRecognition, 0);
    expect(r.run(300).status).toBe("waiting");
  });
});

describe("reset", () => {
  it("returns to rest and waits for the gesture to change", () => {
    const r = rig();
    r.run(600, [p("like")]);
    r.c.reset();
    expect(r.run(1500).shown).toBeNull();
    expect(r.run(600, [p("fist")]).shown?.id).toBe("fist");
    r.move("class_03");
    r.c.reset();
    expect(r.run(100, [NO_HAND]).shown).toBeNull();
  });
});
