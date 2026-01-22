import { Candidate } from "@/polymet/data/types";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface BinaryChoiceCardProps {
  candidate: Candidate;
  attributes: string[];
  userCountry: string | null;
  isSelected: boolean;
  backgroundColor?: string;
  onClick: () => void;
  displayName?: string;
}

export function BinaryChoiceCard({
  candidate,
  attributes,
  userCountry,
  isSelected,
  backgroundColor,
  onClick,
  displayName,
}: BinaryChoiceCardProps) {
  const isCountryAttribute = (name: string) => {
    const lowerName = name.toLowerCase();
    return lowerName.includes("country");
  };
  return (
    <Card
      className={cn(
        "p-6 cursor-pointer transition-all hover:shadow-lg border-2",
        isSelected
          ? "border-primary bg-primary/5"
          : "border-border hover:border-primary/50"
      )}
      style={backgroundColor ? { backgroundColor } : undefined}
      onClick={onClick}
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold">
            {displayName ||
              candidate.name ||
              `Candidate ${candidate.id.substring(0, 4)}`}
          </h3>
          <div
            className={cn(
              "w-5 h-5 rounded-full border-2 flex items-center justify-center transition-all",
              isSelected
                ? "border-primary bg-primary"
                : "border-muted-foreground"
            )}
          >
            {isSelected && (
              <div className="w-2 h-2 rounded-full bg-primary-foreground" />
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3">
  {attributes.map((attr) => {
    // 1. Logic goes inside curly braces {}
    const displayValue = isCountryAttribute(attr) ? userCountry : candidate[attr];
    const finalDisplayValue = attr === "Area type" ? displayValue.split('-')[0].trim() : displayValue;

    // 2. You must now explicitly call 'return' for the JSX
    return (
      <div
        key={attr}
        className="flex items-center justify-between text-sm"
      >
        <span className="text-muted-foreground">{attr.split('-')[0].trim()}:</span>
        <span className="font-medium">
          {finalDisplayValue} {/* 3. Use the new variable here */}
        </span>
      </div>
    );
  })}
</div>
      </div>
    </Card>
  );
}
