/* Keeps the few timestamps the guidance needs (when the engine began starting, when the newest sign was decided) and
   re-evaluates it four times a second while the camera runs. Both the camera overlay and the ASL panel use it. */
import { useEffect, useState } from "react";
import { createStore, useStore } from "../../lib/stores/createStore";
import { aslStore } from "../../lib/stores/stores";
import { deriveAslGuidance, type Guidance } from "./aslGuidance";

/* True while the ASL page is open, so the camera caption can tell "ASL is switching on" from "ASL is not in use". */
export const aslPageOpen = createStore<boolean>(false);

export function useAslGuidance(running: boolean): Guidance {
  const runtime = useStore(aslStore);
  const [now, setNow] = useState(() => Date.now());
  const [resultAt, setResultAt] = useState(0);
  const [startedAt, setStartedAt] = useState(() => (aslStore.get()?.state === "starting" ? Date.now() : 0)); // already loading when this page opened

  useEffect(() => {
    let segments = aslStore.get()?.segments ?? 0;
    let state = aslStore.get()?.state;
    return aslStore.subscribe(() => {
      const next = aslStore.get();
      if (next && next.segments !== segments) { segments = next.segments; if (next.last) setResultAt(Date.now()); } // a new sign was decided
      if (next?.state !== state) { state = next?.state; if (state === "starting") setStartedAt(Date.now()); }
    });
  }, []);

  useEffect(() => {
    if (!running) return undefined;
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, [running]);

  return deriveAslGuidance({ running, runtime, resultAt, startedAt, now });
}
