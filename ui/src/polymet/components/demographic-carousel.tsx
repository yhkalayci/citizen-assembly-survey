import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { DemographicHistogram } from "@/polymet/components/demographic-histogram";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";

interface DemographicData {
  label: string;
  count: number;
  percentage: number;
}

interface DemographicCategory {
  title: string;
  data: DemographicData[];
}

interface DemographicCarouselProps {
  categories: DemographicCategory[];
}

export function DemographicCarousel({ categories }: DemographicCarouselProps) {
  const [currentIndex, setCurrentIndex] = useState(0);

  const handlePrevious = () => {
    setCurrentIndex((prev) => (prev === 0 ? categories.length - 1 : prev - 1));
  };

  const handleNext = () => {
    setCurrentIndex((prev) => (prev === categories.length - 1 ? 0 : prev + 1));
  };

  const currentCategory = categories[currentIndex];

  return (
    <Card className="relative">
      <CardHeader className="pb-4">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">{currentCategory.title}</CardTitle>
          <div className="flex items-center gap-2">
            <span className="text-sm text-muted-foreground">
              {currentIndex + 1} / {categories.length}
            </span>
          </div>
        </div>
      </CardHeader>
      <CardContent>
        <DemographicHistogram
          data={currentCategory.data}
          title={currentCategory.title}
        />

        {/* Navigation Buttons */}
        <div className="flex items-center justify-between mt-6">
          <Button
            variant="outline"
            size="sm"
            onClick={handlePrevious}
            className="gap-2"
          >
            <ChevronLeftIcon className="w-4 h-4" />
            Previous
          </Button>

          {/* Dots Indicator */}
          <div className="flex items-center gap-2">
            {categories.map((_, index) => (
              <button
                key={index}
                onClick={() => setCurrentIndex(index)}
                className={`w-2 h-2 rounded-full transition-all ${
                  index === currentIndex
                    ? "bg-primary w-6"
                    : "bg-muted-foreground/30 hover:bg-muted-foreground/50"
                }`}
                aria-label={`Go to ${categories[index].title}`}
              />
            ))}
          </div>

          <Button
            variant="outline"
            size="sm"
            onClick={handleNext}
            className="gap-2"
          >
            Next
            <ChevronRightIcon className="w-4 h-4" />
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
