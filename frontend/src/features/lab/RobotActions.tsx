/* All 18 robot actions, started by hand. No camera and no model are involved. */
import { ListChecks } from "lucide-react";
import { useState } from "react";
import { RobotStage } from "../../components/robot/RobotStage";
import { useRobotActions } from "../../components/robot/useRobotActions";
import { Button } from "../../components/ui/Button";
import { Panel } from "../../components/ui/Panel";
import { StatusBadge } from "../../components/ui/StatusBadge";
import { backend } from "../../lib/backend/client";
import { COMMAND_NAMES, ALL_GESTURES } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore, robotStore } from "../../lib/stores/stores";
import { notify } from "../../lib/stores/ui";
import type { Verification } from "../../types/lab";
import { ResultsTable, Verdict, type Column } from "./shared";

const ACTIONS = ALL_GESTURES.flatMap((g) => (g.command ? [{ command: g.command, gesture: g.name }] : []));

const COLUMNS: Column<Verification>[] = [
  { title: "Gesture", cell: (r) => ALL_GESTURES.find((g) => g.label === r.gesture)?.name, sort: (r) => r.gesture },
  { title: "Command", cell: (r) => COMMAND_NAMES[r.command as keyof typeof COMMAND_NAMES] },
  { title: "Times issued", cell: (r) => r.times_issued },
  { title: "Robot state", cell: (r) => `${r.state_before} → ${r.state_after}` },
  { title: "Changed", cell: (r) => r.changed.join(", ") || "nothing" },
  { title: "Result", cell: (r) => <Verdict value={r.passed ? "passed" : "failed"} /> },
];

export function RobotActions() {
  const live = useStore(linkStore, isLive);
  const message = useStore(robotStore, (r) => r.last_action?.message);
  const { run, stop } = useRobotActions();
  const [rows, setRows] = useState<Verification[] | null>(null);
  const [busy, setBusy] = useState(false);

  function check() {
    setBusy(true);
    backend.lab<Verification[]>("/verification").then(setRows, (f: Error) => notify(f.message, "error"))
      .finally(() => setBusy(false));
  }

  return (
    <div className="grid min-w-0 gap-4">
      <div className="grid min-w-0 items-start gap-4 lg:grid-cols-2">
        <Panel title="Virtual robot: Joint" aside={<StatusBadge tone="info">Simulated event</StatusBadge>} flush>
          <RobotStage />
          <p className="border-t border-line px-4 py-3 text-sm" role="status">{message ?? "No action yet."}</p>
        </Panel>
        <Panel title="All 18 actions">
          <p className="mb-3 text-sm text-muted">
            Buttons, not recognition. An action that is not possible now says why (Continue needs a pause first).
          </p>
          <div className="grid grid-cols-2 gap-2">
            {ACTIONS.map(({ command, gesture }) => (
              <Button key={command} variant={command === "stop" ? "danger" : "secondary"}
                className="h-auto flex-col items-start! py-2 text-left"
                onClick={() => (command === "stop" ? stop() : run(command))}>
                <span>{COMMAND_NAMES[command]}</span>
                <span className="text-xs font-normal">Gesture: {gesture}</span>
              </Button>
            ))}
          </div>
        </Panel>
      </div>
      {live && (
        <Panel title="Mapping check" aside={
          <Button loading={busy} onClick={check}><ListChecks aria-hidden /> Run the check</Button>}>
          <p className="mb-3 text-sm text-muted">
            Each gesture is held for three scripted seconds through the real command engine, on a separate robot.
            This checks the mapping and the no-repeat rule, not recognition.
          </p>
          {rows && (
            <>
              <p className="mb-2 font-semibold" role="status">
                {rows.filter((r) => r.passed).length} of {rows.length} passed
              </p>
              <ResultsTable caption="Gesture to action check" columns={COLUMNS} rows={rows}
                rowKey={(r) => r.gesture} empty="No rows" />
            </>
          )}
        </Panel>
      )}
    </div>
  );
}
