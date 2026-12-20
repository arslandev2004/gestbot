/* Expandable performance diagnostics. Everything here is measured by the backend or by this page; missing numbers
   are said in words, never shown as 0. The viewport reports its own drawing speed through data attributes. */
import { useEffect, useState } from "react";
import { Facts } from "../../components/ui/Facts";
import { useStore } from "../../lib/stores/createStore";
import { dynamicStore, metricsStore } from "../../lib/stores/stores";

const num = (v: number | null | undefined, unit: string, digits = 0) => (v == null ? "not measured" : `${v.toFixed(digits)} ${unit}`);

function useViewportStats() {
  const [stats, setStats] = useState<{ fps: number | null; ms: number | null; draws: number | null; heap: number | null }>({ fps: null, ms: null, draws: null, heap: null });
  useEffect(() => {
    const timer = setInterval(() => {
      const v = document.querySelector<HTMLElement>("[data-testid=imitation-view]");
      const heap = (performance as unknown as { memory?: { usedJSHeapSize: number } }).memory?.usedJSHeapSize;
      setStats({ fps: v?.dataset.fps ? Number(v.dataset.fps) : null, ms: v?.dataset.renderMs ? Number(v.dataset.renderMs) : null,
        draws: v?.dataset.draws ? Number(v.dataset.draws) : null, heap: heap ? heap / 2 ** 20 : null });
    }, 1000);
    return () => clearInterval(timer);
  }, []);
  return stats;
}

export function Diagnostics() {
  const metrics = useStore(metricsStore);
  const quality = useStore(dynamicStore)?.capture_quality;
  const view = useViewportStats();
  return (
    <details className="rounded-lg border border-line bg-surface" data-testid="diagnostics">
      <summary className="cursor-pointer px-4 py-3 font-semibold">Performance diagnostics</summary>
      <div className="grid gap-3 border-t border-line p-4">
        <Facts items={[
          ["Camera delivers", num(metrics?.camera_fps, "frames/s", 1)],
          ["Recognition processes", num(metrics?.fps, "frames/s", 1)],
          ["Hand detection per frame", num(metrics?.inference_ms, "ms", 0)],
          ["Camera to result (latency)", num(metrics?.latency_ms, "ms", 0)],
          ["Frames skipped", metrics?.dropped_percent == null ? "not measured" : `${metrics.dropped_percent}%`],
          ["Rate the movement model sees", quality?.fps == null ? "not measured" : `${quality.fps} frames/s (needs 8 or more)`],
          ["Humanoid drawing", view.fps == null ? "idle or not measured" : `${view.fps} frames/s, ${num(view.ms, "ms per frame", 1)}`],
          ["Humanoid draws so far", view.draws == null ? "not measured" : String(view.draws)],
          ["Page memory (JS heap)", view.heap == null ? "not available in this browser" : `${view.heap.toFixed(0)} MB`],
        ]} />
        <p className="text-xs text-muted">The humanoid is drawn only while it moves, so its frame rate is low when it rests. Processing below 8 frames/s
          cannot recognise movements; 15 or more is comfortable.</p>
      </div>
    </details>
  );
}
