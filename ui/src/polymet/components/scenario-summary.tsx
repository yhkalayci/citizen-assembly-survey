import { InfoIcon } from "lucide-react";
import { useState } from "react";

interface ScenarioSummaryProps {
  title: string;
  summary: string;
  fullDescription?: string;
}

export function ScenarioSummary({ title, summary, fullDescription }: ScenarioSummaryProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const canExpand = Boolean(fullDescription && fullDescription.length > summary.length);

  return (
    <div className="bg-primary/5 border-l-4 border-primary rounded-lg p-4">
      <div className="flex gap-3">
        <InfoIcon className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />

        <div className="space-y-1">
          <h3 className="font-semibold text-sm">{title}</h3>
          <div 
            onClick={() => canExpand && setIsExpanded(!isExpanded)}
            className={`text-sm text-muted-foreground ${canExpand ? "cursor-pointer hover:text-foreground transition-colors" : ""}`}
          >
            {isExpanded && fullDescription ? (
              <div dangerouslySetInnerHTML={{ __html: fullDescription }} />
            ) : (
              <p>{summary}</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
