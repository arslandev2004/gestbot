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

/* Appears only while stopped: the one way to release the stop. */
export function ReleaseNotice() {
  const latched = useStore(robotStore, (r) => r.latched);
  const { resume } = useRobotActions();
  if (!latched) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t-2 border-danger px-4 py-3">
      <p className="font-medium text-error">Stopped. Gestures cannot release this.</p>
      <Button variant="primary" onClick={resume}><Play aria-hidden /> Resume robot</Button>
    </div>
  );
}
