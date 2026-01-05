import { Candidate } from "@/polymet/data/types";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface RatingScaleProps {
  candidate: Candidate;
  attributes: string[];
  userCountry: string | null;
  scale: string[];
  selectedRating: number | null;
  onRatingChange: (rating: number) => void;
}

export function RatingScale({
  candidate,
  attributes,
  userCountry,
  scale,
  selectedRating,
  onRatingChange,
}: RatingScaleProps) {
  const isCountryAttribute = (name: string) => {
    const lowerName = name.toLowerCase();
    return lowerName.includes("country");
  };
  return (
    <div className="space-y-6">
      <Card className="p-6 border-2 border-border">
        <div className="space-y-4">
          <h3 className="text-lg font-semibold">{candidate.name || `Candidate ${candidate.id.substring(0, 4)}`}</h3>
          <div className="space-y-3">
            {attributes.map((attr) => {
               const displayValue = isCountryAttribute(attr) ? userCountry : candidate[attr];
               return (
              <div key={attr} className="flex justify-between items-center py-2 border-b border-border/50 last:border-0">
                <span className="text-sm text-muted-foreground">{attr}:</span>
                <p className="text-sm font-medium">
                  {displayValue}
                </p>
              </div>
              )
            })}
          </div>
        </div>
      </Card>

      <div className="space-y-3">
        <p className="text-sm font-medium text-center text-muted-foreground">
          Select your rating:
        </p>
        <div className="grid grid-cols-5 gap-3">
          {scale.map((label, index) => {
            const rating = index + 1;
            const isSelected = selectedRating === rating;
            return (
              <button
                key={rating}
                onClick={() => onRatingChange(rating)}
                className={cn(
                  "flex flex-col items-center gap-2 p-4 rounded-lg border-2 transition-all hover:shadow-md",
                  isSelected
                    ? "border-primary bg-primary/10"
                    : "border-border hover:border-primary/50"
                )}
              >
                <div
                  className={cn(
                    "w-10 h-10 rounded-full border-2 flex items-center justify-center font-semibold text-lg transition-all",
                    isSelected
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-muted-foreground text-muted-foreground"
                  )}
                >
                  {rating}
                </div>
                <span
                  className={cn(
                    "text-xs text-center font-medium",
                    isSelected ? "text-foreground" : "text-muted-foreground"
                  )}
                >
                  {label}
                </span>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
