import { Octagon, Play } from "lucide-react";
import { useStore } from "../../lib/stores/createStore";
import { robotStore } from "../../lib/stores/stores";
import { Button } from "../ui/Button";
import { useRobotActions } from "./useRobotActions";

/* Never disabled and never asks for confirmation. */
export function StopButton({ className }: { className?: string }) {
  const { stop } = useRobotActions();
  return (
    <Button variant="danger" className={className} onClick={stop} aria-keyshortcuts="Control+.">
      <Octagon aria-hidden /> Stop robot
    </Button>
  );
}

/* Appears only while stopped. A gesture stop can also be released by a gesture. */
export function ReleaseNotice() {
  const latched = useStore(robotStore, (r) => r.latched);
  const byGesture = useStore(robotStore, (r) => r.state === "stopped" && r.reason.startsWith("gesture:"));
  const { resume } = useRobotActions();
  if (!latched) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t-2 border-danger px-4 py-3">
      <p className="font-medium text-error">
        {byGesture ? "Stopped. Show another gesture to continue." : "Stopped. Gestures cannot release this."}
      </p>
      <Button variant="primary" onClick={resume}><Play aria-hidden /> Resume robot</Button>
    </div>
  );
}
