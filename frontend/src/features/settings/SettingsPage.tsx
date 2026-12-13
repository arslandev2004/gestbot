import { Trash2 } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { Switch } from "../../components/ui/Switch";
import { THRESHOLD } from "../../lib/gestures";
import { CAMERA_CONFIG } from "../../lib/model";
import { useStore } from "../../lib/stores/createStore";
import { commandStore, isLive, linkStore, predictionHistoryStore, predictionStore } from "../../lib/stores/stores";
import { notify, preferenceStore, setPreference, type Theme } from "../../lib/stores/ui";

const THEMES: [Theme, string][] = [["system", "Same as system"], ["light", "Light"], ["dark", "Dark"]];

export function Component() {
  const preferences = useStore(preferenceStore);
  const live = useStore(linkStore, isLive);
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title="Appearance">
        <fieldset>
          <legend className="mb-1 font-medium">Theme</legend>
          {THEMES.map(([value, label]) => (
            <label key={value} className="flex min-h-11 items-center gap-3">
              <input type="radio" name="theme" className="size-5 accent-primary"
                checked={preferences.theme === value} onChange={() => setPreference("theme", value)} />
              {label}
            </label>
          ))}
        </fieldset>
      </Panel>
      <Panel title="Accessibility">
        <Switch label="Reduce motion" hint="Stops robot and page movement. The system setting is also followed."
          checked={preferences.reducedMotion} onChange={(v) => setPreference("reducedMotion", v)} />
        <Switch label="Screen reader announcements" hint="Stop and errors are always announced."
          checked={preferences.announcements} onChange={(v) => setPreference("announcements", v)} />
        <p className="mt-3 text-sm">Keyboard: <kbd className="rounded-sm border border-edge px-1 font-mono">Ctrl</kbd>
          {" + "}<kbd className="rounded-sm border border-edge px-1 font-mono">.</kbd> stops the robot from any screen.</p>
      </Panel>
      <Panel title="Camera" aside={<span className="text-sm text-muted">read only</span>}>
        <Facts items={[
          ["Device", CAMERA_CONFIG.device], ["Resolution", CAMERA_CONFIG.resolution],
          ["Requested frame rate", `${CAMERA_CONFIG.requestedFps} per second`], ["Backend", CAMERA_CONFIG.backend],
          ["Mirrored preview", CAMERA_CONFIG.mirrored], ["Connection", live ? "Through the local backend" : "Not connected"],
        ]} />
      </Panel>
      <Panel title="Recognition">
        <Facts items={[["Confidence threshold", `${THRESHOLD.toFixed(2)} (fixed)`], ["Hands", "Up to two"]]} />
        <Switch label="Show hand skeleton" checked={preferences.skeleton}
          onChange={(v) => setPreference("skeleton", v)} />
      </Panel>
      <Panel title="Privacy">
        <ul className="grid list-disc gap-1 pl-5 text-sm">
          <li>This page never opens your camera. Only the Python backend does, after your click.</li>
          <li>Nothing is uploaded. No analytics, remote fonts or third-party scripts are used.</li>
          <li>Only the theme, motion, announcement and skeleton choices are saved in this browser.</li>
          <li>History and the access token live in memory and are gone when you reload.</li>
          <li>MediaPipe runs only in a sandbox without network access.</li>
        </ul>
        <div className="mt-4">
          <ConfirmDialog title="Clear history?" confirmLabel="Clear history"
            description="Recent events and predictions of this session will be removed."
            onConfirm={() => {
              commandStore.reset(); predictionHistoryStore.reset(); predictionStore.reset();
              notify("History cleared");
            }}
            trigger={<Button><Trash2 aria-hidden /> Clear history</Button>} />
        </div>
      </Panel>
      <Panel title="About">
        <Facts items={[
          ["Application", "Gestro"], ["Interface version", "0.1.0"],
          ["Mode", live ? "Live" : "Simulation"], ["Project", "University graduation project"],
        ]} />
      </Panel>
    </div>
  );
}
