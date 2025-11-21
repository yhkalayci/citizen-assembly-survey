import { GripVerticalIcon, ChevronUpIcon, ChevronDownIcon } from "lucide-react";
import { Candidate } from "@/polymet/data/types";
import { Button } from "@/components/ui/button";

interface RankingCandidateCardProps {
  candidate: Candidate;
  rank: number;
  isDragging?: boolean;
  attributes: string[];
  onMoveUp?: () => void;
  onMoveDown?: () => void;
  isFirst?: boolean;
  isLast?: boolean;
}

export function RankingCandidateCard({
  candidate,
  rank,
  isDragging = false,
  attributes,
  onMoveUp,
  onMoveDown,
  isFirst = false,
  isLast = false,
}: RankingCandidateCardProps) {
  return (
    <div
      className={`
        bg-card border border-border rounded-lg p-4 transition-all
        ${isDragging ? "opacity-50 scale-95" : "opacity-100 scale-100"}
        hover:shadow-md cursor-move
      `}
    >
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2 min-w-[80px]">
          <GripVerticalIcon className="w-5 h-5 text-muted-foreground" />

          <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary text-primary-foreground text-sm font-semibold">
            {rank}
          </div>
        </div>

        <div className="flex-1 grid grid-cols-5 gap-4 items-center">
          <div className="font-semibold">{candidate.name || `Candidate ${candidate.id.substring(0, 4)}`}</div>
          {attributes.map((attr) => (
            <div key={attr} className="text-sm">
              <div className="text-muted-foreground text-xs mb-1">{attr}</div>
              <div className="font-medium">
                {candidate[attr]}
              </div>
            </div>
          ))}
        </div>

        {(onMoveUp || onMoveDown) && (
          <div className="flex flex-col gap-1">
            <Button
              variant="outline"
              size="icon"
              className="h-8 w-8"
              onClick={(e) => {
                e.stopPropagation();
                onMoveUp?.();
              }}
              disabled={isFirst}
              title="Move up"
            >
              <ChevronUpIcon className="h-4 w-4" />
            </Button>
            <Button
              variant="outline"
              size="icon"
              className="h-8 w-8"
              onClick={(e) => {
                e.stopPropagation();
                onMoveDown?.();
              }}
              disabled={isLast}
              title="Move down"
            >
              <ChevronDownIcon className="h-4 w-4" />
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
