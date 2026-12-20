/* The narrow column beside the neighborhood: what was recognised and where the package goes. */
import { HandDrawing } from "../../components/hand/HandDrawing";
import { Button } from "../../components/ui/Button";
import { backend } from "../../lib/backend/client";
import { DELIVERY_MAPPING } from "../../lib/delivery";
import { COMMAND_NAMES, findGesture } from "../../lib/gestures";
import { useStore } from "../../lib/stores/createStore";
import { decisionStore, isLive, linkStore, predictionStore, robotStore } from "../../lib/stores/stores";
import { interactionStore } from "./GestureControl";
import { announce, notify } from "../../lib/stores/ui";

export function NowCard() {
  const prediction = useStore(predictionStore)[0];
  const decision = useStore(decisionStore);
  const gesture = prediction?.status === "recognized" ? findGesture(prediction.label) : undefined;
  const interaction = useStore(interactionStore);
  const delivery = useStore(linkStore, isLive) && interaction?.mode !== "standard"; // Package Delivery has its own mapping
  const command = gesture ? (delivery ? DELIVERY_MAPPING[gesture.label] ?? null : gesture.command) : null;
  return (
    <div className="flex items-center gap-3" data-testid="now-card">
      <div className="grid size-16 shrink-0 place-items-center rounded-md bg-sunken">
        {gesture ? <HandDrawing label={gesture.label} title="" className="h-14 w-12 text-text" />
          : <span className="text-2xl text-muted" aria-hidden>—</span>}
      </div>
      <dl className="min-w-0 text-sm">
        <div><dt className="sr-only">Recognised gesture</dt><dd className="text-base font-semibold" data-testid="now-gesture">{gesture?.name ?? "No gesture"}</dd></div>
        <div className="flex gap-1"><dt className="text-muted">Action:</dt>
          <dd className="font-semibold" data-testid="now-action">{command ? COMMAND_NAMES[command] : "None"}</dd></div>
        <div><dt className="sr-only">Status</dt><dd className="text-xs text-muted break-words">{decision?.message ?? "Show a gesture"}</dd></div>
      </dl>
    </div>
  );
}

export function DestinationPicker() {
  const mission = useStore(robotStore, (r) => r.mission ?? null);
  const latched = useStore(robotStore, (r) => r.latched);
  const current = mission?.destination ?? 3;
  const locked = !mission || latched || mission.package === "delivered";
  const choose = (house: number) => {
    backend.setDestination(house).then(
      () => announce(`Destination: house ${house}.`),
      (error: Error) => notify(error.message, "error"),
    );
  };
  return (
    <div className="grid gap-2">
      <p className="text-sm">Deliver to <strong data-testid="destination">house {current}</strong></p>
      <div role="group" aria-label="Delivery destination" className="grid grid-cols-4 gap-1.5">
        {[1, 2, 3, 4].map((house) => (
          <Button key={house} aria-label={`House ${house}`} aria-pressed={house === current}
            className={house === current ? "border-primary font-bold" : ""} disabled={locked} onClick={() => choose(house)}>{house}</Button>
        ))}
      </div>
      {!mission && <p className="text-xs text-muted">Connect the backend to choose a house and run the mission.</p>}
    </div>
  );
}
