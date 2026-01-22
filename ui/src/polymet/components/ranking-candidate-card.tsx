import { GripVerticalIcon, ChevronUpIcon, ChevronDownIcon } from "lucide-react";
import { Candidate } from "@/polymet/data/types";
import { Button } from "@/components/ui/button";

interface RankingCandidateCardProps {
  candidate: Candidate;
  rank?: number; // Made optional as we might not use it or use label instead
  label: string; // New prop for fixed label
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
    <div
      className={`
        bg-card border border-border rounded-lg p-3 md:p-4 transition-all
        ${isDragging ? "opacity-50 scale-95" : "opacity-100 scale-100"}
        hover:shadow-md cursor-move
      `}
      style={backgroundColor ? { backgroundColor } : undefined}
    >
      <div className="flex items-start md:items-center gap-2 md:gap-3">
        {/* Rank indicator */}
        <div className="flex items-center gap-1 md:gap-2 min-w-[50px] md:min-w-[80px] flex-shrink-0">
          <GripVerticalIcon className="w-4 h-4 md:w-5 md:h-5 text-muted-foreground" />

          <div className="flex items-center justify-center w-7 h-7 md:w-8 md:h-8 rounded-full bg-primary text-primary-foreground text-xs md:text-sm font-semibold flex-shrink-0">
            {label}
          </div>
        </div>

        {/* Attributes grid - responsive layout */}
        <div className="flex-1 min-w-0">
          {/* Desktop: Grid layout with candidate name */}
          <div className="hidden md:grid md:grid-cols-6 gap-3 lg:gap-4 items-center">
            {/* Removed candidate name */}
            {attributes.map((attr) => {
              const displayValue = isCountryAttribute(attr) ? userCountry : candidate[attr];
              const finalDisplayValue = attr === "Area type" ? displayValue.split('-')[0].trim() : displayValue;
              return (
              <div key={attr} className="text-sm min-w-0">
                <div className="text-muted-foreground text-xs mb-1 truncate">
                  {attr.split('-')[0].trim()}
                </div>
                <div className="font-medium text-xs lg:text-sm break-words">
                  {finalDisplayValue}
                </div>
              </div>
            );
          })}
          </div>

          {/* Mobile: Stacked layout without candidate name */}
          <div className="md:hidden flex flex-col gap-2 text-xs">
            {attributes.map((attr) => {
              const displayValue = isCountryAttribute(attr) ? userCountry : candidate[attr];
              const finalDisplayValue = attr === "Area type" ? displayValue.split('-')[0].trim() : displayValue;
              return (
              <div key={attr} className="flex justify-between items-center w-full min-w-0">
                <div className="text-muted-foreground text-[10px] truncate mr-2">
                  {attr.split('-')[0].trim()}
                </div>
                <div className="font-medium break-words leading-tight text-right">
                  {finalDisplayValue}
                </div>
              </div>
              );
            })}
          </div>
        </div>

        {/* Action buttons */}
        {(onMoveUp || onMoveDown) && (
          <div className="flex flex-col gap-1 flex-shrink-0">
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
    </div>
  );
}
