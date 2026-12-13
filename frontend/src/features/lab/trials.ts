/* Simulated test trials. They show how a test session works and say nothing
   about the model. No dataset sample, least of all the sealed test set, is used. */
import { findGesture, GESTURES, THRESHOLD } from "../../lib/gestures";
import { createStore } from "../../lib/stores/createStore";
import { addCapped } from "../../lib/stores/stores";

export const SCENARIOS = {
  correct: "Recognised correctly",
  confused: "Mistaken for a similar gesture",
  low: "Score below the threshold",
  missed: "No hand found",
} as const;

export type Scenario = keyof typeof SCENARIOS;
export type Outcome = "correct" | "incorrect" | "rejected" | "missed";

export interface Trial {
  number: number;
  expected: string;
  predicted: string | null;
  score: number | null;
  outcome: Outcome;
}

export function simulateTrial(expected: string, scenario: Scenario, number: number): Trial {
  if (scenario === "missed") return { number, expected, predicted: null, score: null, outcome: "missed" };
  const similar = findGesture(expected)?.confusedWith
    ?? GESTURES.find((g) => g.label !== expected)?.label ?? expected;
  const predicted = scenario === "confused" ? similar : expected;
  const score = scenario === "correct" ? 0.95 : scenario === "confused" ? 0.86 : 0.62;
  const outcome: Outcome = score < THRESHOLD ? "rejected" : predicted === expected ? "correct" : "incorrect";
  return { number, expected, predicted, score, outcome };
}

export const trialStore = createStore<{ total: number; trials: Trial[] }>({ total: 0, trials: [] });

export function runTrial(expected: string, scenario: Scenario): Trial {
  const number = trialStore.get().total + 1;
  const trial = simulateTrial(expected, scenario, number);
  trialStore.set((s) => ({ total: number, trials: addCapped(s.trials, trial) }));
  return trial;
}
