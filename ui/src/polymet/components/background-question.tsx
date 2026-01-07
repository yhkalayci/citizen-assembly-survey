import { useState } from "react";
import { Button } from "@/components/ui/button";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Label } from "@/components/ui/label";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";

interface BackgroundQuestionProps {
  question: string;
  options: string[];
  selectedValue?: string;
  onAnswer: (answer: string) => void;
  onNext: () => void;
}

export function BackgroundQuestion({
  question,
  options,
  selectedValue,
  onAnswer,
  onNext,
}: BackgroundQuestionProps) {
  const [selected, setSelected] = useState<string>(selectedValue || "");

  const handleSelect = (value: string) => {
    setSelected(value);
    onAnswer(value);
  };

  const handleNext = () => {
    if (selected) {
      onNext();
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-start gap-2">
        <h2 className="text-2xl font-semibold flex-1">{question}</h2>
        <TextToSpeechButton text={question} className="mt-1" />
      </div>

      <RadioGroup
        value={selected}
        onValueChange={handleSelect}
        className="space-y-3"
      >
        {options.map((option, index) => (
          <div
            key={index}
            className="flex items-center space-x-3 p-4 border border-border rounded-lg hover:bg-accent/50 transition-colors cursor-pointer"
            onClick={() => handleSelect(option)}
          >
            <RadioGroupItem value={option} id={`option-${index}`} />

            <Label
              htmlFor={`option-${index}`}
              className="flex-1 cursor-pointer text-base"
            >
              {option}
            </Label>
          </div>
        ))}
      </RadioGroup>

      <div className="flex justify-end pt-4">
        <Button onClick={handleNext} disabled={!selected} size="lg">
          Next
        </Button>
      </div>
    </div>
  );
}
