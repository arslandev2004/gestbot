import { Play, Send, Square } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { Select } from "../../components/ui/Select";
import { findGesture, ALL_GESTURES, THRESHOLD } from "../../lib/gestures";
import { simulator, type SimulatedHand } from "../../lib/mock/simulator";
import { useStore } from "../../lib/stores/createStore";
import { interpretationStore, robotStore, sessionStore } from "../../lib/stores/stores";
import { announce } from "../../lib/stores/ui";

const DEMO = ["palm", "one", "two_up", "one", "like", "rock", "stop_inverted", ""];
const DEMO_STEP_MS = 2500;

const options = ALL_GESTURES.map((g) => <option key={g.label} value={g.label}>{g.name}</option>);

export function SimulatorPanel() {
  const [params] = useSearchParams();
  const [first, setFirst] = useState(findGesture(params.get("gesture"))?.label ?? "one");
  const [second, setSecond] = useState("");
  const [score, setScore] = useState("0.95");
  const [handedness, setHandedness] = useState<"Left" | "Right">("Right");
  const [demo, setDemo] = useState(false);
  const running = useStore(sessionStore) === "running";
  const latched = useStore(robotStore, (r) => r.latched);
  const playing = demo && running && !latched;

  const send = useCallback((hands: SimulatedHand[]) => {
    simulator.showHands(hands);
    announce(interpretationStore.get());
  }, []);

  useEffect(() => {
    if (!playing) return;
    let step = 0;
    const timer = setInterval(() => {
      const label = DEMO[step++ % DEMO.length];
      send(label ? [{ label, score: 0.95, handedness: "Right" }] : []);
    }, DEMO_STEP_MS);
    return () => clearInterval(timer);
  }, [playing, send]);

  /* An emergency stop also ends the demonstration. */
  useEffect(() => robotStore.subscribe(() => {
    if (robotStore.get().latched) setDemo(false);
  }), []);

  function submit(event: FormEvent) {
    event.preventDefault();
    const hands: SimulatedHand[] = [];
    if (first) hands.push({ label: first, score: Number(score), handedness });
    if (first && second) {
      hands.push({ label: second, score: Number(score), handedness: handedness === "Right" ? "Left" : "Right" });
    }
    send(hands);
  }

  return (
    <Panel title="Simulated input" aside={<span className="text-sm text-muted">stands in for the camera</span>}>
      <form onSubmit={submit} className="grid items-end gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Select label="Gesture" value={first} onChange={(e) => setFirst(e.target.value)}>
          {options}<option value="">No hand</option>
        </Select>
        <Select label="Model score" value={score} onChange={(e) => setScore(e.target.value)}>
          <option value="0.95">0.95 (accepted)</option>
          <option value="0.62">0.62 (below {THRESHOLD.toFixed(2)})</option>
        </Select>
        <Select label="Hand" value={handedness} onChange={(e) => setHandedness(e.target.value as "Left" | "Right")}>
          <option>Right</option><option>Left</option>
        </Select>
        <Select label="Second hand" value={second} onChange={(e) => setSecond(e.target.value)}>
          <option value="">None</option>{options}
        </Select>
        <div className="flex flex-wrap gap-2 sm:col-span-2 xl:col-span-4">
          <Button type="submit" variant="primary" disabled={!running}><Send aria-hidden /> Send gesture</Button>
          <Button disabled={!running || latched} onClick={() => setDemo(!playing)}>
            {playing ? <Square aria-hidden /> : <Play aria-hidden />}
            {playing ? "Stop demo" : "Play demo sequence"}
          </Button>
          {!running && <p className="self-center text-sm text-muted">Start the simulation first.</p>}
        </div>
      </form>
    </Panel>
  );
}
