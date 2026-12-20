import { FlaskConical, Play, RotateCcw } from "lucide-react";
import { useState } from "react";
import { HandDrawing } from "../../components/hand/HandDrawing";
import { Button, ButtonLink } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { EmptyState } from "../../components/ui/EmptyState";
import { Panel } from "../../components/ui/Panel";
import { Select } from "../../components/ui/Select";
import { StatusBadge, type Tone } from "../../components/ui/StatusBadge";
import { formatScore } from "../../lib/format";
import { GESTURES, gestureName, type Category } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { announce, notify } from "../../lib/stores/ui";
import { runTrial, SCENARIOS, trialStore, type Outcome, type Scenario } from "./trials";

const CATEGORIES: (Category | "All")[] = ["All", "Safety", "Movement", "Emotion", "Function", "No command"];
const OUTCOMES: Record<Outcome, [Tone, string]> = {
  correct: ["ok", "Correct"], incorrect: ["error", "Incorrect"],
  rejected: ["warning", "Rejected"], missed: ["off", "Missed"],
};

const Result = ({ outcome }: { outcome: Outcome }) => (
  <StatusBadge tone={OUTCOMES[outcome][0]}>{OUTCOMES[outcome][1]}</StatusBadge>
);

export function ManualSimulation() {
  const [category, setCategory] = useState<Category | "All">("All");
  const [expected, setExpected] = useState("fist");
  const [scenario, setScenario] = useState<Scenario>("correct");
  const { trials, total } = useStore(trialStore);
  const choices = GESTURES.filter((g) => category === "All" || g.category === category);
  const latest = trials[0];
  const count = (outcome: Outcome) => trials.filter((t) => t.outcome === outcome).length;

  return (
    <div className="grid min-w-0 gap-4">
      <p className="border-l-3 border-info py-1 pl-3 text-sm">
        <strong>Simulation, not evaluation.</strong> You choose what happens, so these results measure nothing.
      </p>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Set up a trial">
          <form className="grid gap-3" onSubmit={(e) => {
            e.preventDefault();
            const trial = runTrial(expected, scenario);
            announce(`Trial ${trial.number}: ${OUTCOMES[trial.outcome][1]}`);
          }}>
            <Select label="Gesture category" value={category} onChange={(e) => {
              const next = e.target.value as Category | "All";
              setCategory(next);
              setExpected(GESTURES.find((g) => next === "All" || g.category === next)?.label ?? "fist");
            }}>
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </Select>
            <Select label="Expected gesture" value={expected} onChange={(e) => setExpected(e.target.value)}>
              {choices.map((g) => <option key={g.label} value={g.label}>{g.name}</option>)}
            </Select>
            <fieldset>
              <legend className="mb-1 text-sm font-medium">Scenario to simulate</legend>
              {(Object.keys(SCENARIOS) as Scenario[]).map((key) => (
                <label key={key} className="flex min-h-11 items-center gap-3">
                  <input type="radio" name="scenario" className="size-5 accent-primary"
                    checked={scenario === key} onChange={() => setScenario(key)} />
                  {SCENARIOS[key]}
                </label>
              ))}
            </fieldset>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" variant="primary"><Play aria-hidden /> Run trial</Button>
              <ButtonLink to={`/library/${expected}`}>How to make it</ButtonLink>
            </div>
          </form>
        </Panel>
        <Panel title="Latest result" aside={<StatusBadge tone="info">Simulated</StatusBadge>}>
          {latest ? (
            <div className="grid gap-3">
              <HandDrawing label={latest.expected} className="h-40 w-full"
                title={`Placeholder drawing of ${gestureName(latest.expected)}`} />
              <dl className="grid grid-cols-3 gap-2">
                <div><dt className="text-sm text-muted">Expected</dt><dd className="font-semibold">{gestureName(latest.expected)}</dd></div>
                <div><dt className="text-sm text-muted">Predicted</dt><dd className="font-semibold">{gestureName(latest.predicted)}</dd></div>
                <div><dt className="text-sm text-muted">Model score</dt><dd className="font-semibold tabular-nums">{formatScore(latest.score)}</dd></div>
              </dl>
              <div><Result outcome={latest.outcome} /></div>
            </div>
          ) : (
            <EmptyState icon={FlaskConical} title="No trials yet">Choose a gesture and run a trial.</EmptyState>
          )}
        </Panel>
      </div>
      <Panel title="Session summary" aside={
        <ConfirmDialog title="Clear this test session?" confirmLabel="Clear trials"
          description="All trials in this session will be removed. This cannot be undone."
          onConfirm={() => { trialStore.reset(); notify("Test session cleared"); }}
          trigger={<Button disabled={total === 0}><RotateCcw aria-hidden /> Clear session</Button>} />}>
        <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {(Object.keys(OUTCOMES) as Outcome[]).map((outcome) => (
            <div key={outcome}><dt className="text-sm text-muted">{OUTCOMES[outcome][1]}</dt>
              <dd className="text-xl font-semibold tabular-nums" data-testid={`count-${outcome}`}>{count(outcome)}</dd></div>
          ))}
        </dl>
        <div className="mt-4 max-h-80 overflow-auto" tabIndex={0} role="region" aria-label="Trial history table">
          <table className="w-full text-left text-sm">
            <caption className="pb-2 text-left text-muted">Trial history, newest first (last 50)</caption>
            <thead><tr className="border-b border-line">
              {["#", "Expected", "Predicted", "Score", "Result"].map((h) => <th key={h} scope="col" className="p-2">{h}</th>)}
            </tr></thead>
            <tbody>
              {trials.map((t) => (
                <tr key={t.number} className="border-b border-line">
                  <th scope="row" className="p-2 tabular-nums">{t.number}</th>
                  <td className="p-2">{gestureName(t.expected)}</td>
                  <td className="p-2">{gestureName(t.predicted)}</td>
                  <td className="p-2 tabular-nums">{formatScore(t.score)}</td>
                  <td className="p-2"><Result outcome={t.outcome} /></td>
                </tr>
              ))}
              {trials.length === 0 && <tr><td colSpan={5} className="p-2 text-muted">No trials yet</td></tr>}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
