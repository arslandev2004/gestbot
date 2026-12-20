/* The interactive experiences, each a focused workspace over the same camera session and humanoid. */
import { useSearchParams } from "react-router";
import { ImitationWorkspace } from "./ImitationPage";

const MODES = [{ id: "live", label: "Live Imitation" }, { id: "teach", label: "Teach & Replay" }] as const;

/* Robot Teaching: one workspace, two modes. Switching keeps the camera and humanoid; Teach asks before discarding. */
export function RobotTeaching() {
  const [params, setParams] = useSearchParams();
  const mode = params.get("mode") === "teach" ? "teach" : "live";
  const switcher = (
    <div role="tablist" aria-label="Robot Teaching mode" className="inline-flex rounded-lg border border-line bg-sunken p-1">
      {MODES.map((m) => (
        <button key={m.id} type="button" role="tab" id={`mode-${m.id}`} aria-selected={mode === m.id} aria-controls="activity-panel"
          onClick={() => mode !== m.id && setParams(m.id === "live" ? {} : { mode: m.id }, { replace: true })}
          className={`min-h-10 rounded-md px-4 text-sm font-semibold ${mode === m.id ? "bg-primary text-on-primary" : "text-muted hover:text-fg"}`}>{m.label}</button>
      ))}
    </div>
  );
  return <ImitationWorkspace fixed={mode} header={switcher} />;
}
export const RecognizeSigns = () => <ImitationWorkspace fixed="asl" />;
export const QuickPractice = () => <ImitationWorkspace fixed="academy" />;
