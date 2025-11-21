import { useState, useEffect } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { RankingGrid } from "@/polymet/components/ranking-grid";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { useSurvey } from "@/context/survey-context";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyRanking() {
  const { sessionId, questionIndex } = useParams<{
    sessionId: string;
    questionIndex: string;
  }>();
  const navigate = useNavigate();
  const { surveyData, isLoading } = useSurvey();
  const currentSessionId = parseInt(sessionId || "1");
  const currentQuestionIndex = parseInt(questionIndex || "0");
  const sessionIndex = currentSessionId - 1;

  const [responses, setResponses] = useState<any>(() => {
    const saved = localStorage.getItem(ANSWERS_KEY);
    const parsed = saved ? JSON.parse(saved) : {};
    return {
      demographic_info: parsed.demographic_info || {},
      rankings: parsed.rankings || {},
      binaryChoice: parsed.binaryChoice || {},
      ratings: parsed.ratings || {},
      attributeSelection: parsed.attributeSelection || {}
    };
  });

  const [hasInteracted, setHasInteracted] = useState<boolean>(false);

  // Reset hasInteracted when question changes
  useEffect(() => {
    setHasInteracted(false);
  }, [currentSessionId, currentQuestionIndex]);

  if (isLoading || !surveyData || !surveyData.topics) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  const topic = surveyData.topics[sessionIndex];
  const currentQuestion = topic?.ranking_questions ? topic.ranking_questions[currentQuestionIndex] : undefined;

  const handleRankingChange = (ranking: string[]) => {
    if (!currentQuestion) return;

    setHasInteracted(true);
    const updatedResponses = {
      ...responses,
      rankings: {
        ...responses.rankings,
        [currentQuestion.id]: ranking,
      },
    };
    setResponses(updatedResponses);
    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedResponses));
  };

  const handleNext = () => {
    if (
      !hasInteracted ||
      !responses.rankings[currentQuestion?.id || ""] ||
      responses.rankings[currentQuestion?.id || ""].length === 0
    )
      return;
    navigate(getNextRoute());
  };

  const handleBack = () => {
    navigate(getPreviousRoute());
  };

  const getNextRoute = () => {
    if (!topic) return "/";

    const nextQuestionIndex = currentQuestionIndex + 1;

    if (nextQuestionIndex < topic.ranking_questions.length) {
      // Next question in same session
      return `/ranking/${currentSessionId}/${nextQuestionIndex}`;
    } else {
      // Go to attribute selection for this session
      return `/attribute-selection/${currentSessionId}`;
    }
  };

  const getPreviousRoute = () => {
    if (currentQuestionIndex > 0) {
      // Go back to previous question in same session
      return `/ranking/${currentSessionId}/${currentQuestionIndex - 1}`;
    } else {
      // Go back to last rating question
      const ratingLastIndex = topic.rating_questions?.length
        ? topic.rating_questions.length - 1
        : 0;
      return `/rating/${currentSessionId}/${ratingLastIndex}`;
    }
  };

  if (!topic || !currentQuestion) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <SurveyCard className="p-8">
          <div className="text-center space-y-4">
            <p className="text-muted-foreground">Question not found.</p>
            <Link to="/">
              <Button>Return to Home</Button>
            </Link>
          </div>
        </SurveyCard>
      </div>
    );
  }

  // Calculate step
  const backgroundQuestionsCount = surveyData["demographic info"]?.length || 0;
  const previousSessionsQuestions = sessionIndex * 10;
  const binaryChoiceCount = topic.pairwise_questions?.length || 0;
  const ratingCount = topic.rating_questions?.length || 0;

  const currentStep =
    backgroundQuestionsCount +
    previousSessionsQuestions +
    1 + // instruction
    binaryChoiceCount +
    ratingCount +
    currentQuestionIndex + 1;

  const totalSteps = backgroundQuestionsCount + (surveyData.topics.length * 10);
  
  const candidates = currentQuestion.candidates || [];
  const attributes = candidates.length > 0 && candidates[0] ? Object.keys(candidates[0]).filter(k => k !== 'id') : [];

  return (
    <div className="min-h-screen p-6">
      <div className="w-full max-w-6xl mx-auto space-y-6">
        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <ScenarioSummary
          title={topic.short_name}
          summary={topic.description.substring(0, 100) + "..."}
        />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold">
                Rank the candidates
              </h2>
              <div className="bg-muted/50 border border-border rounded-lg p-4">
                <p className="text-sm text-muted-foreground">
                  Drag and drop candidates to rank them.
                </p>
              </div>
            </div>
            <RankingGrid
              candidates={candidates}
              attributes={attributes}
              question="Rank the candidates"
              instructions="Drag and drop candidates to rank them."
              initialRanking={responses.rankings?.[currentQuestion.id]}
              onRankingChange={handleRankingChange}
              showHeader={false}
            />

            <div className="space-y-3 pt-4 border-t border-border">
              {!hasInteracted && (
                <p className="text-sm text-muted-foreground text-center">
                  Please drag and drop to rank the candidates before continuing
                </p>
              )}
              <div className="flex justify-between">
                <Button variant="outline" size="lg" onClick={handleBack}>
                  Back
                </Button>
                <Button
                  disabled={
                    !hasInteracted ||
                    !responses.rankings?.[currentQuestion.id] ||
                    responses.rankings?.[currentQuestion.id].length === 0
                  }
                  size="lg"
                  onClick={handleNext}
                >
                  Next
                </Button>
              </div>
            </div>
          </div>
        </SurveyCard>
      </div>
    </div>
  );
}
