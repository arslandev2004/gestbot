import { ChartColumn, Grid3x3 } from "lucide-react";
import { PredictionHistory } from "../../components/history/PredictionHistory";
import { EmptyState } from "../../components/ui/EmptyState";
import { Facts } from "../../components/ui/Facts";
import { Panel } from "../../components/ui/Panel";
import { Tabs } from "../../components/ui/Tabs";
import { THRESHOLD } from "../../lib/gestures";
import { COMPARISON, MODEL } from "../../lib/model";

const Missing = () => <span className="text-muted">Not trained</span>;

export function Component() {
  return (
    <>
      <p className="border-l-3 border-info py-1 pl-3 text-sm">
        Figures here are copied from the project records. <strong>Validation results come from dataset images,
        not from your camera.</strong> Live accuracy has not been measured, and the final test has not been run.
      </p>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Model information">
          <Facts items={[
            ["Algorithm", MODEL.algorithm], ["Version", `${MODEL.name} ${MODEL.version}`],
            ["Trees", MODEL.trees], ["Input features", MODEL.inputFeatures],
            ["Number of classes", MODEL.classCount], ["Accepts from score", THRESHOLD.toFixed(2)],
          ]} />
        </Panel>
        <Panel title="Live measurements" aside={<span className="text-sm text-muted">awaiting live recognition</span>}>
          <Facts items={[
            ["Frames per second", "Not measured"], ["Inference latency", "Not measured"],
            ["Live accuracy", "Not measured"], ["Final test accuracy", "Not evaluated"],
          ]} />
          <p className="mt-3 text-sm text-muted">
            A model score is the share of trees voting for a label. It is not a calibrated probability.
          </p>
        </Panel>
      </div>
      <Panel title="Validation comparison">
        <div className="overflow-x-auto" tabIndex={0} role="region" aria-label="Model comparison table">
          <table className="w-full text-left text-sm">
            <caption className="pb-2 text-left text-muted">
              Validation set, {MODEL.validationHands.toLocaleString("en")} hands. Not live.
            </caption>
            <thead><tr className="border-b border-line">
              <th scope="col" className="p-2">Model</th><th scope="col" className="p-2 text-right">Accuracy</th>
              <th scope="col" className="p-2 text-right">Macro F1</th>
            </tr></thead>
            <tbody className="tabular-nums">
              {COMPARISON.map((row) => (
                <tr key={row.model} className="border-b border-line">
                  <th scope="row" className="p-2 font-medium">{row.model}</th>
                  <td className="p-2 text-right">{row.accuracy ?? <Missing />}</td>
                  <td className="p-2 text-right">{row.f1 ?? <Missing />}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
      <Panel title="Details">
        <Tabs label="Performance details" tabs={[
          { id: "classes", label: "Per class", content: (
            <EmptyState icon={ChartColumn} title="Per-class results are not shown yet">
              The stored reports are private files. They will appear once the backend can serve them.
            </EmptyState>) },
          { id: "matrix", label: "Confusion matrix", content: (
            <EmptyState icon={Grid3x3} title="Confusion matrix is not shown yet">
              A placeholder: no values are drawn until the backend serves the stored validation matrix.
            </EmptyState>) },
          { id: "history", label: "Recognition history", content: (
            <div className="grid gap-2">
              <p className="text-sm text-muted">This session, simulated. Not a measurement of the model.</p>
              <PredictionHistory limit={20} />
            </div>) },
        ]} />
      </Panel>
    </>
  );
}
