/* Feeds the controller from the recognition events and reports its decision ten times a second. */
import { useCallback, useEffect, useState } from "react";
import { aslStore, dynamicStore, predictionStore } from "../../lib/stores/stores";
import { LiveImitation, type LiveView, type Mode } from "./live";

export function useLiveImitation(mode: Mode): { view: LiveView; reset: () => void; controller: LiveImitation } {
  const [controller] = useState(() => new LiveImitation());
  const [view, setView] = useState<LiveView>({ shown: null, serial: 0, status: "waiting", detail: "Show a gesture to the camera" });
  useEffect(() => {
    const update = () => {
      const next = controller.tick(performance.now());
      setView((old) => (JSON.stringify(old) === JSON.stringify(next) ? old : next));
    };
    controller.onDynamic(dynamicStore.get(), performance.now()); // the baseline: nothing old is replayed
    const offs = [
      predictionStore.subscribe(() => { controller.onPredictions(predictionStore.get(), performance.now()); update(); }),
      dynamicStore.subscribe(() => { controller.onDynamic(dynamicStore.get(), performance.now()); update(); }),
    ];
    offs.push(aslStore.subscribe(() => {
      const asl = aslStore.get();
      controller.onAsl(asl?.last ?? null, asl?.segments ?? -1, performance.now());
      update();
    }));
    const timer = setInterval(update, 100);
    return () => { clearInterval(timer); offs.forEach((off) => off()); };
  }, [controller]);
  useEffect(() => controller.setMode(mode), [controller, mode]);
  const reset = useCallback(() => controller.reset(), [controller]);
  return { view, reset, controller };
}
