import { Video } from "lucide-react";
import { useParams } from "react-router";
import { NotFound } from "../../components/feedback/RouteError";
import { HandIllustration } from "../../components/hand/HandIllustration";
import { ButtonLink } from "../../components/ui/Button";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { findGesture, gestureName, SAFETY_STOP } from "../../lib/gestures";

const VIEWS = { palm: "Palm side", back: "Back of the hand", either: "Either side" };

export function Component() {
  const gesture = findGesture(useParams().gesture);
  if (!gesture) return <NotFound />;
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title="Hand shape" aside={<span className="text-sm text-muted">drawing, not a photograph</span>}>
        <HandIllustration label={gesture.label} className="mx-auto h-72 w-auto" title={`Drawing of the ${gesture.name} hand shape`} />
      </Panel>
      <Panel title="How to make it">
        <div className="grid gap-4">
          <p>{gesture.description}</p>
          <Facts items={[
            ["Category", gesture.category],
            ["Robot action", gesture.action],
            ["Towards the camera", VIEWS[gesture.view]],
            ["Which hand", "Left or right; same action"],
            ["Can be confused with", gesture.confusedWith ? gestureName(gesture.confusedWith) : "Nothing notable"],
          ]} />
          {gesture.note && <p className="text-sm text-warning">{gesture.note}</p>}
          {gesture.command === "stop" && (
            <p className="text-sm">
              {SAFETY_STOP.has(gesture.label) && "One accepted frame stops the robot. "}
              Only the Resume button releases a stop.
            </p>
          )}
          <div><ButtonLink to={`/studio/deliver?gesture=${gesture.label}`} variant="primary">
            <Video aria-hidden /> Practise in Live Studio
          </ButtonLink></div>
        </div>
      </Panel>
    </div>
  );
}
