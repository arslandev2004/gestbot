import { Check, Trash2 } from "lucide-react";
import { Button } from "../../components/ui/Button";
import { ConfirmDialog } from "../../components/ui/ConfirmDialog";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { Switch } from "../../components/ui/Switch";
import { THRESHOLD } from "../../lib/gestures";
import { CAMERA_CONFIG } from "../../lib/model";
import { useStore } from "../../lib/stores/createStore";
import { commandStore, isLive, linkStore, predictionHistoryStore, predictionStore } from "../../lib/stores/stores";
import { ACCENTS, notify, preferenceStore, setPreference, type Accent, type SidebarMode, type Theme } from "../../lib/stores/ui";
import { cx } from "../../lib/format";

const THEMES: [Theme, string][] = [["system", "System"], ["light", "Light"], ["dark", "Dark"]];
const ACCENT_NAMES: Record<Accent, string> = { blue: "Electric Blue", violet: "Violet", emerald: "Emerald", cyan: "Cyan", orange: "Orange", rose: "Rose" };
const SIDEBARS: [SidebarMode, string, string][] = [
  ["auto", "Automatic", "Full on wide screens, icons only on medium ones, a menu on small ones"],
  ["expanded", "Expanded", "Always show the names"],
  ["compact", "Compact", "Icons only, for the most room"],
];

/* A miniature of the app drawn with the tokens of one theme and accent, so a choice can be seen before it is made. */
function Mini({ theme, accent }: { theme: "light" | "dark"; accent: Accent }) {
  return (
    <div data-theme={theme} data-accent={accent} aria-hidden className="flex h-full min-w-0 flex-1 bg-bg text-text">
      <div className="grid w-1/4 content-start gap-1 border-r border-line bg-surface p-1.5">
        <span className="h-1.5 rounded-full bg-primary" /><span className="h-1.5 rounded-full bg-line" /><span className="h-1.5 rounded-full bg-line" />
      </div>
      <div className="grid flex-1 content-start gap-1.5 p-2">
        <span className="h-2 w-1/2 rounded-full bg-text/70" />
        <span className="h-6 rounded-sm border border-line bg-surface" />
        <span className="h-3 w-2/5 rounded-sm bg-primary" />
      </div>
    </div>
  );
}

function ThemeChoice({ value, label, checked, accent, onSelect }: { value: Theme; label: string; checked: boolean; accent: Accent; onSelect: () => void }) {
  return (
    <label className="grid cursor-pointer gap-1.5 text-sm">
      <input type="radio" name="theme" className="peer sr-only" checked={checked} onChange={onSelect} />
      <span className={cx("flex h-20 overflow-hidden rounded-md border border-line transition-shadow peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[var(--color-focus)]",
        checked && "ring-2 ring-primary")}>
        {value === "system" ? <><Mini theme="light" accent={accent} /><Mini theme="dark" accent={accent} /></> : <Mini theme={value} accent={accent} />}
      </span>
      <span className={cx("text-center", checked ? "font-semibold" : "text-muted")}>{label}</span>
    </label>
  );
}

export function Component() {
  const preferences = useStore(preferenceStore);
  const live = useStore(linkStore, isLive);
  return (
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Panel title="Appearance">
        <div className="grid gap-5">
          <fieldset>
            <legend className="mb-2 font-medium">Theme</legend>
            <div className="grid grid-cols-3 gap-3">
              {THEMES.map(([value, label]) => (
                <ThemeChoice key={value} value={value} label={label} accent={preferences.accent} checked={preferences.theme === value}
                  onSelect={() => setPreference("theme", value)} />
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-2 font-medium">Accent colour</legend>
            <div className="flex flex-wrap gap-3">
              {ACCENTS.map((accent) => (
                <label key={accent} className="grid cursor-pointer justify-items-center gap-1 text-xs">
                  <input type="radio" name="accent" className="peer sr-only" checked={preferences.accent === accent} onChange={() => setPreference("accent", accent)} />
                  <span data-accent={accent} aria-hidden
                    className={cx("grid size-10 place-items-center rounded-full bg-primary transition-transform peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[var(--color-focus)] hover:scale-105",
                      preferences.accent === accent && "ring-2 ring-text ring-offset-2 ring-offset-surface")}>
                    {preferences.accent === accent && <Check className="size-5 text-on-primary" />}
                  </span>
                  <span className={preferences.accent === accent ? "font-semibold" : "text-muted"}>{ACCENT_NAMES[accent]}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <div className="flex flex-wrap items-center gap-3 rounded-md border border-line bg-sunken p-3" aria-label="Preview">
            <span className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-on-primary">Primary</span>
            <span className="rounded-md border border-edge bg-surface px-3 py-1.5 text-sm">Secondary</span>
            <span className="rounded-full bg-tint px-3 py-1 text-xs font-medium text-primary">Badge</span>
            <span className="text-sm text-primary underline">Link</span>
            <span className="rounded-md bg-danger px-3 py-1.5 text-sm font-semibold text-on-danger">Stop</span>
          </div>
        </div>
      </Panel>
      <Panel title="Sidebar">
        <fieldset>
          <legend className="sr-only">Sidebar</legend>
          {SIDEBARS.map(([value, label, hint]) => (
            <label key={value} className="flex min-h-11 items-start gap-3 py-1.5">
              <input type="radio" name="sidebar" className="mt-1 size-5 accent-primary" checked={preferences.sidebar === value} onChange={() => setPreference("sidebar", value)} />
              <span><span className="font-medium">{label}</span><span className="block text-sm text-muted">{hint}</span></span>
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
          <li>Only your look-and-feel choices (theme, accent colour, sidebar, motion, announcements, skeleton) are saved in this browser.</li>
          <li>History lives in memory and is gone when you reload.</li>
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
