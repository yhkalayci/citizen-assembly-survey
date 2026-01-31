import { useState, useMemo } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { Button } from "@/components/ui/button";
import { useSurvey } from "@/context/survey-context";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";
import { Input } from "@/components/ui/input";
import { getVisibleDemographicQuestions, getTotalQuestionsCount } from "@/lib/survey-utils";
import { useEffect } from "react";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyBackground() {
  const { questionId } = useParams<{ questionId: string }>();
  const { surveyData, isLoading, saveDemographics } = useSurvey();
  const navigate = useNavigate();
  
  // 1. Initialize Responses from LocalStorage
  const [responses, setResponses] = useState<any>(() => {
    let saved = null;
    if (typeof window !== 'undefined') {
        saved = localStorage.getItem(ANSWERS_KEY);
    }
    const parsed = saved ? JSON.parse(saved) : {};
    return {
      demographic_info: parsed.demographic_info || {},
      rankings: parsed.rankings || {},
      binaryChoice: parsed.binaryChoice || {},
      ratings: parsed.ratings || {},
      attributeSelection: parsed.attributeSelection || {}
    };
  });

  // 2. Identify all potential questions
  const allBackgroundQuestions = surveyData?.["demographic info"] || [];

  // 3. Find the Country question ID dynamically
  const countryQuestion = allBackgroundQuestions.find(q => 
    q.question.toLowerCase().includes("country") || 
    q.question.toLowerCase().includes("residence")
  );
  const countryQuestionId = countryQuestion?.id;
  const userCountry = countryQuestionId ? responses.demographic_info[countryQuestionId] : null;

  // 4. Create the visible subset of questions
  const visibleQuestions = useMemo(
    () => getVisibleDemographicQuestions(allBackgroundQuestions, userCountry),
    [allBackgroundQuestions, userCountry]
  );

  // 5. Navigation & Current Question Logic
  const currentIndex = parseInt(questionId || "1") - 1;
  const currentQuestion = visibleQuestions[currentIndex];
  const currentQuestionId = currentQuestion?.id;
  const currentAnswer = currentQuestionId ? responses.demographic_info[currentQuestionId] ?? "" : "";
  const hasOptions = !!(currentQuestion?.options && currentQuestion.options.length > 0);

  // 6. Handle "Question Not Found" and Fallback
  useEffect(() => {
    if (isLoading) return;
    if (!currentQuestion && visibleQuestions.length > 0 && currentIndex >= visibleQuestions.length) {
       navigate(`/background/${visibleQuestions.length}`, { replace: true });
    }
  }, [currentQuestion, visibleQuestions, currentIndex, navigate, isLoading]);

  if (isLoading || !surveyData) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  const handleAnswer = (answer: string) => {
    if (!currentQuestionId) return;
    const updatedResponses = {
      ...responses,
      demographic_info: {
        ...responses.demographic_info,
        [currentQuestionId]: answer,
      },
    };
    setResponses(updatedResponses);
    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedResponses));
  };

  const handleNext = async () => {
    if (!currentQuestionId) return;
    const currentValue = responses.demographic_info[currentQuestionId];
    if (!currentValue || (typeof currentValue === "string" && currentValue.trim().length === 0)) return;
    
    // Navigate based on the visibleQuestions array length
    if (currentIndex < visibleQuestions.length - 1) {
      navigate(`/background/${currentIndex + 2}`);
    } else {
      try {
        await saveDemographics(responses.demographic_info);
        navigate("/instruction/1");
      } catch (e) {
        console.error(e);
        alert("Failed to submit demographics. Please try again.");
      }
    }
  };

  const handleBack = () => {
    if (currentIndex > 0) {
      navigate(`/background/${currentIndex}`);
    } else {
      navigate("/");
    }
  };

  if (!currentQuestion) {
    // If we are redirecting, return null to avoid flash
    if (!isLoading && visibleQuestions.length > 0 && currentIndex >= visibleQuestions.length) {
        return null;
    }
    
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

  // 7. Calculate Progress
  const currentStep = currentIndex + 1;
  const totalSteps = getTotalQuestionsCount(surveyData, userCountry);

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-3xl space-y-6">
        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-4">
              <div className="flex items-center gap-2">
                <h2 className="text-2xl font-semibold flex-1">
                  {currentQuestion.question}
                </h2>
                <TextToSpeechButton text={currentQuestion.question} />
              </div>
              <div className="space-y-3">
                {hasOptions ? (
                  currentQuestion.options?.map((option) => (
                    <label
                      key={option}
                      className="flex items-center gap-3 p-4 border border-border rounded-lg cursor-pointer hover:bg-muted/50 transition-colors"
                    >
                      <input
                        type="radio"
                        name="background-question"
                        value={option}
                        checked={currentAnswer === option}
                        onChange={(e) => handleAnswer(e.target.value)}
                        className="w-4 h-4"
                      />
                      <span className="text-foreground">{option}</span>
                    </label>
                  ))
                ) : (
                  <Input
                    value={currentAnswer}
                    onChange={(e) => handleAnswer(e.target.value)}
                    placeholder="Enter your response"
                  />
                )}
              </div>
            </div>
            
            <div className="space-y-3">
              {(!currentAnswer || currentAnswer.trim().length === 0) && (
                <p className="text-sm text-muted-foreground text-center">
                  Please select an answer to continue
                </p>
              )}
              <div className="flex justify-between">
                <Button variant="outline" size="lg" onClick={handleBack}>
                  Back
                </Button>
                <Button
                  disabled={!currentAnswer || currentAnswer.trim().length === 0}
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
