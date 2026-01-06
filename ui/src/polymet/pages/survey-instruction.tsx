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

  if (isLoading || !surveyData) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  const topic = surveyData.topics[sessionIndex];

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

  // Calculate step roughly
  const backgroundCount = surveyData["demographic info"].length;
  // Previous sessions complete
  const previousSessionsQuestions = sessionIndex * 14; 
  
  const currentStep = backgroundCount + previousSessionsQuestions;
  const totalSteps = backgroundCount + (surveyData.topics.length * 14);

  // Determine next route
  const nextRoute = `/binary-choice/${currentSessionId}/0`;

  // Determine previous route
  const getPreviousRoute = () => {
    if (currentSessionId === 1) {
      // Go back to last background question
      return `/background/${backgroundCount}`;
    } else {
      // Go back to attribute selection of previous session
      const prevSessionId = currentSessionId - 1;
      return `/attribute-selection/${prevSessionId}`;
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-4xl space-y-6">
        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-4">
                <h1 className="text-3xl font-bold">{topic.short_name}</h1>
                <TextToSpeechButton text={topic.description} />
              </div>
              <div className="h-1 w-20 bg-primary rounded-full" />
            </div>

            <div className="prose prose-sm max-w-none">
              {topic.description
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
