/* The picture shown in the floating camera window of immersive mode: the real camera when connected, the simulated
   hand otherwise. It replaces the page's own preview while immersive, so frames are decoded once. */
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { SimulatedPreview } from "./CameraPanel";
import { CameraStatus } from "./CameraStatus";
import { Preview, useSession, Waiting } from "./Live";

export function ImmersiveCamera() {
  const live = useStore(linkStore, isLive);
  const session = useSession();
  const running = session?.state === "running";
  return (
    <div className="relative grid aspect-[4/3] w-full place-items-center overflow-hidden bg-well text-sm text-on-well">
      {live ? (
        <>
          <Waiting session={session} />
          <Preview running={running} />
          <CameraStatus running={running} />
        </>
      ) : <SimulatedPreview />}
    </div>
  );
}
