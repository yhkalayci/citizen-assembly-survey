import { useState } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { Button } from "@/components/ui/button";
import { useSurvey } from "@/context/survey-context";
import { DemographicQuestion } from "@/polymet/data/types";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

interface SurveyResponses {
  demographic_info: Record<number, string>; // Changed from background to demographic_info to match backend key roughly
  // We will keep other keys consistent with submission logic later
  [key: string]: any; 
}

export function SurveyBackground() {
  const { questionId } = useParams<{ questionId: string }>();
  // Backend IDs might not be sequential 1, 2, 3. They are DB IDs.
  // However, for routing, we might want to use index or ID.
  // The Welcome page links to /background/1.
  // If we use index, it's cleaner.
  // Let's assume route param is INDEX (1-based) for navigation simplicity, 
  // or we find the question by ID.
  // The backend ID is what we need for submission.
  
  const { surveyData, isLoading, saveDemographics } = useSurvey();
  const navigate = useNavigate();
  
  // If using index in URL:
  const currentIndex = parseInt(questionId || "1") - 1;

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

  if (isLoading || !surveyData) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  const backgroundQuestions = surveyData["demographic info"];
  const currentQuestion = backgroundQuestions[currentIndex];
  const currentQuestionId = currentQuestion?.id;

  

  const handleAnswer = (answer: string) => {
    if (!currentQuestionId) return;
    const updatedResponses = {
      ...responses,
      demographic_info: {
        ...responses.demographic_info,
        [currentQuestionId]: answer, // Store by DB ID
      },
    };
    setResponses(updatedResponses);
    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedResponses));
  };

  const handleNext = async () => {
    if (!currentQuestionId || !responses.demographic_info[currentQuestionId]) return;
    
    if (currentIndex < backgroundQuestions.length - 1) {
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
    navigate(getPreviousRoute());
  };

  const getNextRoute = () => {
    if (currentIndex < backgroundQuestions.length - 1) {
      return `/background/${currentIndex + 2}`;
    } else {
      return "/instruction/1";
    }
  };

  const getPreviousRoute = () => {
    if (currentIndex > 0) {
      return `/background/${currentIndex}`;
    } else {
      return "/";
    }
  };

  if (!currentQuestion) {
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

  const currentStep = currentIndex + 1;
  // 14 questions per topic (5 pairwise, 5 ratings, 3 rankings, 1 attr)
  const totalSteps = backgroundQuestions.length + (surveyData.topics.length * 14);

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-3xl space-y-6">
        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-4">
              <h2 className="text-2xl font-semibold">
                {currentQuestion.question}
              </h2>
              <div className="space-y-3">
                {currentQuestion.options.map((option) => (
                  <label
                    key={option}
                    className="flex items-center gap-3 p-4 border border-border rounded-lg cursor-pointer hover:bg-muted/50 transition-colors"
                  >
                    <input
                      type="radio"
                      name="background-question"
                      value={option}
                      checked={
                        responses.demographic_info[currentQuestionId!] === option
                      }
                      onChange={(e) => handleAnswer(e.target.value)}
                      className="w-4 h-4"
                    />

                    <span className="text-foreground">{option}</span>
                  </label>
                ))}
              </div>
            </div>
            <div className="space-y-3">
              {!responses.demographic_info[currentQuestionId!] && (
                <p className="text-sm text-muted-foreground text-center">
                  Please select an answer to continue
                </p>
              )}
              <div className="flex justify-between">
                <Button variant="outline" size="lg" onClick={handleBack}>
                  Back
                </Button>
                <Button
                  disabled={!responses.demographic_info[currentQuestionId!]}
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
