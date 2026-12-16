import { useStore } from "../../lib/stores/createStore";
import { announcementStore, preferenceStore } from "../../lib/stores/ui";

/* Two live regions for screen readers. Stop and errors are assertive and are
   announced even when routine announcements are switched off. */
export function Announcer() {
  const { polite, urgent } = useStore(announcementStore);
  const enabled = useStore(preferenceStore, (p) => p.announcements);
  return (
    <>
      <div className="sr-only" aria-live="polite">{enabled ? polite : ""}</div>
      <div className="sr-only" role="alert">{urgent}</div>
    </>
  );
}
