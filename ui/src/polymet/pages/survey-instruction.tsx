import { useParams, Link } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { Button } from "@/components/ui/button";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";
import { useSurvey } from "@/context/survey-context";

export function SurveyInstruction() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { surveyData, isLoading } = useSurvey();
  const currentSessionId = parseInt(sessionId || "1");
  const sessionIndex = currentSessionId - 1;

  // Determine loading/error state
  const isDataMissing = !surveyData || !surveyData.topics;
  const showLoading = isLoading || isDataMissing;

  // Safe access to data
  const topic = !showLoading && surveyData && surveyData.topics ? surveyData.topics[sessionIndex] : null;
  const backgroundCount = !showLoading && surveyData ? (surveyData["demographic info"]?.length || 0) : 0;
  
  const previousSessionsQuestions = sessionIndex * 14; 
  const currentStep = backgroundCount + previousSessionsQuestions;
  const totalSteps = (!showLoading && surveyData) ? (backgroundCount + (surveyData.topics.length * 14)) : 0;

  const nextRoute = `/binary-choice/${currentSessionId}/0`;

  const getPreviousRoute = () => {
    if (currentSessionId === 1) {
      return `/background/${backgroundCount}`;
    } else {
      const prevSessionId = currentSessionId - 1;
      return `/attribute-selection/${prevSessionId}`;
    }
  };

  if (showLoading) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  // NOTE: Even though we have an early return above, there are no hooks declared after it.
  // However, to be absolutely safe against "Rendered fewer hooks" errors if any invisible hooks exist,
  // we could nest everything. But simpler verification shows no hooks after this.
  // The user reported crash #300. If this persists, something else is wrong.
  // Let's try to KEEP the early return for Loading as it's cleaner, but ensure NO access to 'topic' before it.
  
  if (!topic) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <SurveyCard className="p-8">
          <div className="text-center space-y-4">
            <p className="text-muted-foreground">Session not found.</p>
            <Link to="/">
              <Button>Return to Home</Button>
            </Link>
          </div>
        </SurveyCard>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-4xl space-y-6">
        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-4">
                <h1 className="text-3xl font-bold">{topic.short_name}</h1>
                <TextToSpeechButton text={topic.description || ""} />
              </div>
              <div className="h-1 w-20 bg-primary rounded-full" />
            </div>

            <div className="prose prose-sm max-w-none">
              {(topic.description || "")
                .split("\n\n")
                .map((paragraph, index) => (
                  <p
                    key={index}
                    className="text-muted-foreground leading-relaxed"
                  >
                    {paragraph}
                  </p>
                ))}
            </div>

            <div className="bg-muted/50 border border-border rounded-lg p-4">
              <h3 className="font-semibold mb-2">What to Expect</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">1.</span>
                  <span>Choose between two candidates (5 questions)</span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">2.</span>
                  <span>
                    Rate individual candidates on a 5-point scale (5 questions)
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">3.</span>
                  <span>
                    Rank 5 candidates by dragging and dropping (3 questions)
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">4.</span>
                  <span>
                    Select the 5 most important demographic attributes (1
                    question)
                  </span>
                </li>
              </ul>
            </div>

            <div className="flex justify-between pt-4">
              <Link to={getPreviousRoute()}>
                <Button variant="outline" size="lg" className="px-8">
                  Back
                </Button>
              </Link>
              <Link to={nextRoute}>
                <Button size="lg" className="px-8">
                  Continue to Questions
                </Button>
              </Link>
            </div>
          </div>
        </SurveyCard>
      </div>
    </div>
  );
}
