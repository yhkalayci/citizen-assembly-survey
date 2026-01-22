import { GripVerticalIcon, ChevronUpIcon, ChevronDownIcon } from "lucide-react";
import { Candidate } from "@/polymet/data/types";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface RankingCandidateCardProps {
  candidate: Candidate;
  rank?: number;
  label: string;
  isDragging?: boolean;
  attributes: string[];
  userCountry: string | null;
  backgroundColor?: string;
  onMoveUp?: () => void;
  onMoveDown?: () => void;
  isFirst?: boolean;
  isLast?: boolean;
}

export function RankingCandidateCard({
  candidate,
  rank,
  label,
  isDragging = false,
  attributes,
  userCountry,
  backgroundColor,
  onMoveUp,
  onMoveDown,
  isFirst = false,
  isLast = false,
}: RankingCandidateCardProps) {
  const isCountryAttribute = (name: string) => {
    const lowerName = name.toLowerCase();
    return lowerName.includes("country");
  };

  return (
    <Card
      className={cn(
        "p-3 md:p-6 transition-all hover:shadow-md border-2", // Reduced mobile padding for compactness
        isDragging ? "opacity-50 scale-95" : "opacity-100 scale-100",
        "border-border hover:border-primary/50"
      )}
      style={backgroundColor ? { backgroundColor } : undefined}
    >
      <div className="space-y-3 md:space-y-4">
        {/* Header: Grip + Title + Buttons */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <GripVerticalIcon className="w-4 h-4 md:w-5 md:h-5 text-muted-foreground cursor-move flex-shrink-0" />
            <h3 className="text-sm md:text-base font-semibold whitespace-nowrap">Candidate {label}</h3>
          </div>

          {(onMoveUp || onMoveDown) && (
            <div className="flex gap-1 flex-shrink-0">
              <Button
                variant="outline"
                size="icon"
                className="h-7 w-7 md:h-8 md:w-8"
                onClick={(e) => {
                  e.stopPropagation();
                  onMoveUp?.();
                }}
                disabled={isFirst}
                title="Move up"
              >
                <ChevronUpIcon className="h-3 w-3 md:h-4 md:w-4" />
              </Button>
              <Button
                variant="outline"
                size="icon"
                className="h-7 w-7 md:h-8 md:w-8"
                onClick={(e) => {
                  e.stopPropagation();
                  onMoveDown?.();
                }}
                disabled={isLast}
                title="Move down"
              >
                <ChevronDownIcon className="h-3 w-3 md:h-4 md:w-4" />
              </Button>
            </div>
          )}
        </div>

        {/* Attributes List */}
        <div className="grid grid-cols-1 gap-2 md:gap-3">
          {attributes.map((attr) => {
            const displayValue = isCountryAttribute(attr) ? userCountry : candidate[attr];
            const finalDisplayValue = attr === "Area type" ? displayValue.split('-')[0].trim() : displayValue;
            
            return (
              <div key={attr} className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">{attr.split('-')[0].trim()}:</span>
                <span className="font-medium text-right pl-2">
                  {finalDisplayValue}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </Card>
  );
}
