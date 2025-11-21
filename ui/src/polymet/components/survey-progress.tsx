interface SurveyProgressProps {
  currentStep: number;
  totalSteps: number;
  label?: string;
}

export function SurveyProgress({
  currentStep,
  totalSteps,
  label,
}: SurveyProgressProps) {
  const percentage = (currentStep / totalSteps) * 100;

  return (
    <div className="w-full space-y-2">
      <div className="flex justify-between items-center text-sm">
        <span className="text-muted-foreground">
          {label || `Question ${currentStep} of ${totalSteps}`}
        </span>
        <span className="font-medium">{Math.round(percentage)}%</span>
      </div>
      <div className="w-full h-2 bg-secondary rounded-full overflow-hidden">
        <div
          className="h-full bg-primary transition-all duration-300 ease-out"
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}
