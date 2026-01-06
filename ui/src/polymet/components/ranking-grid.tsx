import { useState, useEffect, useMemo } from "react";
import { RankingCandidateCard } from "@/polymet/components/ranking-candidate-card";
import { Candidate } from "@/polymet/data/types";
import { Button, type ButtonProps } from "@/components/ui/button";

interface RankingGridProps {
  candidates: Candidate[];
  attributes: string[];
  userCountry: string | null;
  question: string;
  instructions: string;
  initialRanking?: string[];
  onRankingChange: (ranking: string[]) => void;
  onNext?: () => void;
  showHeader?: boolean;
}

type DragEventLike = {
  preventDefault: () => void;
};

export function RankingGrid({
  candidates,
  attributes,
  userCountry,
  question,
  instructions,
  initialRanking,
  onRankingChange,
  onNext,
  showHeader = true,
}: RankingGridProps) {
  const candidateColors = useMemo(() => {
    const palette = ["#CDDAE680", "#E6D8CC80", "#CCE0D280", "#DCCCE680", "#E6E2CC80"];
    const colors: Record<string, string> = {};
    candidates.forEach((candidate, index) => {
      if (index < palette.length) {
        colors[candidate.id] = palette[index];
      }
    });
    return colors;
  }, [candidates]);

  const [rankedCandidates, setRankedCandidates] = useState<Candidate[]>(() => {
    if (initialRanking && initialRanking.length > 0) {
      return initialRanking
        .map((id) => candidates.find((c) => c.id === id))
        .filter((c): c is Candidate => c !== undefined);
    }
    return candidates;
  });

  const [draggedIndex, setDraggedIndex] = useState<number | null>(null);
  const [dragOverIndex, setDragOverIndex] = useState<number | null>(null);

  useEffect(() => {
    const nextRanking: Candidate[] =
      initialRanking && initialRanking.length > 0
        ? initialRanking
            .map((id) => candidates.find((candidate) => candidate.id === id))
            .filter((candidate): candidate is Candidate => candidate !== undefined)
        : [...candidates];

    setRankedCandidates((previous: Candidate[]) => {
      const previousIds = previous.map((candidate: Candidate) => candidate.id);
      const nextIds = nextRanking.map((candidate: Candidate) => candidate.id);
      const isSameOrder =
        previousIds.length === nextIds.length &&
        previousIds.every((id: string, index: number) => id === nextIds[index]);

      return isSameOrder ? previous : nextRanking;
    });
  }, [candidates, initialRanking]);

  useEffect(() => {
    onRankingChange(rankedCandidates.map((candidate: Candidate) => candidate.id));
  }, [rankedCandidates]);

  const handleDragStart = (index: number) => {
    setDraggedIndex(index);
  };

  const handleDragOver = (event: DragEventLike, index: number) => {
    event.preventDefault();
    setDragOverIndex(index);
  };

  const handleDragEnd = () => {
    if (
      draggedIndex !== null &&
      dragOverIndex !== null &&
      draggedIndex !== dragOverIndex
    ) {
      const newRanking = [...rankedCandidates];
      const [draggedItem] = newRanking.splice(draggedIndex, 1);
      newRanking.splice(dragOverIndex, 0, draggedItem);
      setRankedCandidates(newRanking);
    }
    setDraggedIndex(null);
    setDragOverIndex(null);
  };

  const handleDragLeave = () => {
    setDragOverIndex(null);
  };

  const handleMoveUp = (index: number) => {
    if (index === 0) return;
    const newRanking = [...rankedCandidates];
    [newRanking[index - 1], newRanking[index]] = [
      newRanking[index],
      newRanking[index - 1],
    ];

    setRankedCandidates(newRanking);
  };

  const handleMoveDown = (index: number) => {
    if (index === rankedCandidates.length - 1) return;
    const newRanking = [...rankedCandidates];
    [newRanking[index], newRanking[index + 1]] = [
      newRanking[index + 1],
      newRanking[index],
    ];

    setRankedCandidates(newRanking);
  };

  return (
    <div className="space-y-6">
      {showHeader && (
        <div className="space-y-3">
          <h2 className="text-2xl font-semibold">{question}</h2>
          <div className="bg-muted/50 border border-border rounded-lg p-4">
            <p className="text-sm text-muted-foreground">{instructions}</p>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {/* Desktop header */}
        <div className="hidden md:flex items-center gap-2 md:gap-3 text-sm font-medium text-muted-foreground mb-2">
          <div className="min-w-[50px] md:min-w-[80px]">Rank</div>
          <div className="flex-1 grid grid-cols-6 gap-3 lg:gap-4">
            <div>Candidate</div>
            {attributes.map((attr) => (
              <div key={attr} className="truncate">
                {attr}
              </div>
            ))}
          </div>
          <div className="w-[68px]">Actions</div>
        </div>

        {/* Mobile header - simplified */}
        <div className="md:hidden flex items-center gap-2 text-xs font-medium text-muted-foreground mb-2 px-1">
          <div className="min-w-[50px]">Rank</div>
          <div className="flex-1">Candidate Attributes</div>
          <div className="w-[60px] text-right">Actions</div>
        </div>

        {rankedCandidates.map((candidate, index) => (
          <div
            key={candidate.id}
            draggable
            onDragStart={() => handleDragStart(index)}
            onDragOver={(e) => handleDragOver(e, index)}
            onDragEnd={handleDragEnd}
            onDragLeave={handleDragLeave}
            className={`
              transition-all
              ${dragOverIndex === index && draggedIndex !== index ? "border-t-2 border-primary pt-2" : ""}
            `}
          >
            <RankingCandidateCard
              candidate={candidate}
              rank={index + 1}
              isDragging={draggedIndex === index}
              userCountry = {userCountry}
              attributes={attributes}
              backgroundColor={candidateColors[candidate.id]}
              onMoveUp={() => handleMoveUp(index)}
              onMoveDown={() => handleMoveDown(index)}
              isFirst={index === 0}
              isLast={index === rankedCandidates.length - 1}
            />
          </div>
        ))}
      </div>

      <div className="flex flex-col md:flex-row justify-between items-center gap-3 md:gap-4 pt-4">
        <p className="text-xs md:text-sm text-muted-foreground text-center md:text-left">
          Drag candidates or use arrow buttons to reorder • Rank 1 = Best
          representative
        </p>
        {onNext && (
          <Button onClick={onNext} size="lg" className="w-full md:w-auto">
            Next
          </Button>
        )}
      </div>
    </div>
  );
}
