import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { CheckIcon } from "lucide-react";

interface AttributeSelectorProps {
  attributes: string[];
  selectedAttributes: string[];
  maxSelection: number;
  onSelectionChange: (attributes: string[]) => void;
}

export function AttributeSelector({
  attributes,
  selectedAttributes,
  maxSelection,
  onSelectionChange,
}: AttributeSelectorProps) {
  const handleToggle = (attribute: string) => {
    if (selectedAttributes.includes(attribute)) {
      onSelectionChange(
        selectedAttributes.filter((attr) => attr !== attribute)
      );
    } else if (selectedAttributes.length < maxSelection) {
      onSelectionChange([...selectedAttributes, attribute]);
    }
  };

  const isMaxReached = selectedAttributes.length >= maxSelection;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-muted-foreground">
          Selected: {selectedAttributes.length} / {maxSelection}
        </p>
        {isMaxReached && (
          <p className="text-sm font-medium text-primary">
            Maximum selection reached
          </p>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {attributes.map((attribute) => {
          const isSelected = selectedAttributes.includes(attribute);
          const isDisabled = !isSelected && isMaxReached;

          return (
            <Card
              key={attribute}
              className={cn(
                "p-4 cursor-pointer transition-all border-2",
                isSelected
                  ? "border-primary bg-primary/5"
                  : isDisabled
                    ? "border-border bg-muted/30 opacity-50 cursor-not-allowed"
                    : "border-border hover:border-primary/50 hover:shadow-md"
              )}
              onClick={() => !isDisabled && handleToggle(attribute)}
            >
              <div className="flex items-center justify-between gap-3">
                <span
                  className={cn(
                    "text-sm font-medium",
                    isSelected ? "text-foreground" : "text-muted-foreground"
                  )}
                >
                  {attribute}
                </span>
                <div
                  className={cn(
                    "w-6 h-6 rounded border-2 flex items-center justify-center flex-shrink-0 transition-all",
                    isSelected
                      ? "border-primary bg-primary"
                      : "border-muted-foreground"
                  )}
                >
                  {isSelected && (
                    <CheckIcon className="w-4 h-4 text-primary-foreground" />
                  )}
                </div>
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
