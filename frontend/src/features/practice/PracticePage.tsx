/* Practice Lab: try gestures freely, follow a guided session, read the results; research tools are under Advanced. */
import { useSearchParams } from "react-router";
import { Tabs } from "../../components/ui/Tabs";
import { DatasetTest } from "../lab/DatasetTest";
import { GuidedTest } from "../lab/GuidedTest";
import { LiveTest } from "../lab/LiveTest";
import { ManualSimulation } from "../lab/ManualSimulation";
import { ModelTest } from "../lab/ModelTest";
import { Results } from "../lab/Results";
import { RobotActions } from "../lab/RobotActions";
import { NeedsBackend } from "../lab/shared";
import { Diagnostics } from "../imitation/Diagnostics";
import { QuickPractice } from "../imitation/Workspaces";
import { Component as Performance } from "../performance/PerformancePage";

const SECTIONS = ["quick", "guided", "results", "advanced"] as const;

function Advanced() {
  const [params, setParams] = useSearchParams();
  const mode = params.get("mode") ?? "model";
  return (
    <div className="grid gap-4">
      <p className="max-w-2xl text-sm text-muted">Research tools: model tests, dataset tests, validation figures and live measurements.</p>
      <Tabs label="Advanced tool" value={mode} onChange={(next) => setParams({ section: "advanced", mode: next }, { replace: true })} tabs={[
        { id: "model", label: "Model test", content: <NeedsBackend><ModelTest /></NeedsBackend> },
        { id: "live", label: "Live test", content: <LiveTest /> },
        { id: "dataset", label: "Dataset test", content: <NeedsBackend><DatasetTest /></NeedsBackend> },
        { id: "manual", label: "Manual simulation", content: <div className="grid min-w-0 gap-4"><RobotActions /><ManualSimulation /></div> },
        { id: "performance", label: "Model performance", content: <Performance /> },
        { id: "diagnostics", label: "Diagnostics", content: <Diagnostics /> },
      ]} />
    </div>
  );
}

export function Component() {
  const [params, setParams] = useSearchParams();
  const section = SECTIONS.find((s) => s === params.get("section")) ?? "quick";
  return (
    <Tabs label="Practice" value={section} onChange={(next) => setParams({ section: next }, { replace: true })} tabs={[
      { id: "quick", label: "Quick practice", content: <QuickPractice /> },
      { id: "guided", label: "Guided practice", content: <NeedsBackend><GuidedTest /></NeedsBackend> },
      { id: "results", label: "Results", content: <NeedsBackend><Results /></NeedsBackend> },
      { id: "advanced", label: "Advanced", content: <Advanced /> },
    ]} />
  );
}
