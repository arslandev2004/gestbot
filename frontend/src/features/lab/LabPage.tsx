import { useSearchParams } from "react-router";
import { Tabs } from "../../components/ui/Tabs";
import { useStore } from "../../lib/stores/createStore";
import { isLive, linkStore } from "../../lib/stores/stores";
import { DatasetTest } from "./DatasetTest";
import { GuidedTest } from "./GuidedTest";
import { LiveTest } from "./LiveTest";
import { ModelTest } from "./ModelTest";
import { ManualSimulation } from "./ManualSimulation";
import { Results } from "./Results";
import { RobotActions } from "./RobotActions";
import { NeedsBackend } from "./shared";

export function Component() {
  const [params, setParams] = useSearchParams();
  const live = useStore(linkStore, isLive);
  const mode = params.get("mode") ?? (live ? "guided" : "manual");
  return (
    <Tabs label="Test mode" value={mode} onChange={(next) => setParams({ mode: next }, { replace: true })} tabs={[
      { id: "live", label: "Live test", content: <LiveTest /> },
      { id: "model", label: "Model test", content: <NeedsBackend><ModelTest /></NeedsBackend> },
      { id: "guided", label: "Guided test", content: <NeedsBackend><GuidedTest /></NeedsBackend> },
      { id: "dataset", label: "Dataset test", content: <NeedsBackend><DatasetTest /></NeedsBackend> },
      { id: "manual", label: "Manual simulation", content: (
        <div className="grid min-w-0 gap-4"><RobotActions /><ManualSimulation /></div>) },
      { id: "results", label: "Results", content: <NeedsBackend><Results /></NeedsBackend> },
    ]} />
  );
}
