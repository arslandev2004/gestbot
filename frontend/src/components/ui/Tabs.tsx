import * as RadixTabs from "@radix-ui/react-tabs";
import type { ReactNode } from "react";

export function Tabs({ label, tabs, value, onChange }:
  { label: string; tabs: { id: string; label: string; content: ReactNode }[];
    value?: string; onChange?: (id: string) => void }) {
  return (
    <RadixTabs.Root value={value} onValueChange={onChange}
      defaultValue={value === undefined ? tabs[0]?.id : undefined}>
      <RadixTabs.List aria-label={label} className="mb-4 flex flex-wrap border-b border-line">
        {tabs.map((tab) => (
          <RadixTabs.Trigger key={tab.id} value={tab.id}
            className="min-h-11 border-b-3 border-transparent px-4 data-[state=active]:border-primary data-[state=active]:font-semibold">
            {tab.label}
          </RadixTabs.Trigger>
        ))}
      </RadixTabs.List>
      {tabs.map((tab) => (
        <RadixTabs.Content key={tab.id} value={tab.id}>{tab.content}</RadixTabs.Content>
      ))}
    </RadixTabs.Root>
  );
}
