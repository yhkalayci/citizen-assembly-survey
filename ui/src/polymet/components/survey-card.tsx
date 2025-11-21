import { ReactNode } from "react";

interface SurveyCardProps {
  children: ReactNode;
  className?: string;
}

export function SurveyCard({ children, className = "" }: SurveyCardProps) {
  return (
    <div
      className={`bg-card border border-border rounded-lg shadow-sm ${className}`}
    >
      {children}
    </div>
  );
}
