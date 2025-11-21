import { InfoIcon } from "lucide-react";

interface ScenarioSummaryProps {
  title: string;
  summary: string;
}

export function ScenarioSummary({ title, summary }: ScenarioSummaryProps) {
  return (
    <div className="bg-primary/5 border-l-4 border-primary rounded-lg p-4">
      <div className="flex gap-3">
        <InfoIcon className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />

        <div className="space-y-1">
          <h3 className="font-semibold text-sm">{title}</h3>
          <p className="text-sm text-muted-foreground">{summary}</p>
        </div>
      </div>
    </div>
  );
}
