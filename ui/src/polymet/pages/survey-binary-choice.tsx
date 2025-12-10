import { useState, useEffect, useMemo} from "react";
import { useParams, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { BinaryChoiceCard } from "@/polymet/components/binary-choice-card";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { useSurvey } from "@/context/survey-context";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { 
  shuffleArray, // Although you might not need this here, it's available
  usePermutedAttributes 
} from "@/hooks/usePermutation";




const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyBinaryChoice() {
  const { sessionId, questionIndex } = useParams();
  const navigate = useNavigate();
  const { surveyData, isLoading } = useSurvey();
  const [selectedChoice, setSelectedChoice] = useState<string | null>(null);

  const currentSessionId = Number(sessionId) || 1;
  const sessionIndex = currentSessionId - 1;
  const topic = surveyData?.topics?.[sessionIndex];
  const currentQuestionIndex = Number(questionIndex) || 0;
  const currentQuestion = topic?.pairwise_questions?.[currentQuestionIndex]; 

  const attributes = currentQuestion 
      ? Object.keys(currentQuestion.candidate1).filter(k => k !== 'id')
      : []; 
  
  // C. This hook MUST be called UNCONDITIONALLY here.
  const permutedAttributes = usePermutedAttributes(attributes, topic?.short_name || 'default');
  

  useEffect(() => {
      if (!currentQuestion) {
        setSelectedChoice(null);
        return;
    }
  const saved = localStorage.getItem(ANSWERS_KEY);
  if (saved) {
    const data = JSON.parse(saved);
    const binaryChoice = data.binaryChoice || {};
    const answer = binaryChoice[currentQuestion.id];
    setSelectedChoice(answer || null);
  } else {
    setSelectedChoice(null);
  }
  }, [sessionId, questionIndex, currentQuestion]);

  if (!topic) {
    return <div>Session not found</div>;
  }
  if (isLoading || !surveyData) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }
  if (!currentQuestion) {
  return <div>Question not found</div>;
  }

  const totalQuestions = topic.pairwise_questions.length;

  



  // Calculate progress
  const backgroundQuestionsCount = surveyData["demographic info"].length;
  const previousSessionsQuestions = sessionIndex * 14;
  // Instruction page was +1 step.
  const currentStep =
    backgroundQuestionsCount +
    previousSessionsQuestions +
    //1 + // Instruction page
    currentQuestionIndex +
    1;

  // Load saved answer


  // Save answer
  const handleSelection = (candidateId: string) => {
    if (!currentQuestion) return;
    setSelectedChoice(candidateId);
    
    const saved = localStorage.getItem(ANSWERS_KEY);
    const data = saved ? JSON.parse(saved) : {};
    const updatedData = {
        demographic_info: data.demographic_info || {},
        rankings: data.rankings || {},
        binaryChoice: data.binaryChoice || {},
        ratings: data.ratings || {},
        attributeSelection: data.attributeSelection || {}
    };

    updatedData.binaryChoice[currentQuestion.id] = candidateId;

    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedData));
  };

  const handleNext = () => {
    if (!selectedChoice) return;
    navigate(getNextRoute());
  };

  const handleBack = () => {
    navigate(getPreviousRoute());
  };

  const getNextRoute = () => {
    if (currentQuestionIndex < totalQuestions - 1) {
      return `/binary-choice/${sessionId}/${currentQuestionIndex + 1}`;
    } else {
      return `/rating/${sessionId}/0`;
    }
  };

  const getPreviousRoute = () => {
    if (currentQuestionIndex > 0) {
      return `/binary-choice/${sessionId}/${currentQuestionIndex - 1}`;
    } else {
      return `/instruction/${sessionId}`;
    }
  };

  if (!currentQuestion) {
    return <div>Question not found</div>;
  }

  // Extract attributes from candidate (excluding id)
  const totalSteps = backgroundQuestionsCount + (surveyData.topics.length * 14);
  return (
    <div className="space-y-6">
      <SurveyProgress
        currentStep={currentStep}
        totalSteps={totalSteps}
      />

      <ScenarioSummary title={topic.short_name} summary={topic.description.substring(0, 100) + "..."} />

      <SurveyCard className="p-8">
        <div className="space-y-6">
          <div className="space-y-2">
            <p className="text-sm text-muted-foreground">
              Question {currentQuestionIndex + 1} of {totalQuestions}
            </p>
            <h2 className="text-2xl font-bold">Which candidate would you prefer?</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <BinaryChoiceCard
              candidate={currentQuestion.candidate1}
              attributes={permutedAttributes}
              isSelected={selectedChoice === currentQuestion.candidate1.id}
              onClick={() => handleSelection(currentQuestion.candidate1.id)}
            />

            <BinaryChoiceCard
              candidate={currentQuestion.candidate2}
              attributes={permutedAttributes}
              isSelected={selectedChoice === currentQuestion.candidate2.id}
              onClick={() => handleSelection(currentQuestion.candidate2.id)}
            />
          </div>

          <div className="space-y-3 pt-4">
            {!selectedChoice && (
              <p className="text-sm text-muted-foreground text-center">
                Please select one candidate to continue
              </p>
            )}
            <div className="flex items-center justify-between">
              <Button variant="outline" size="lg" onClick={handleBack}>
                <ChevronLeftIcon className="w-4 h-4 mr-2" />
                Back
              </Button>
              <Button size="lg" disabled={!selectedChoice} onClick={handleNext}>
                Next
                <ChevronRightIcon className="w-4 h-4 ml-2" />
              </Button>
            </div>
          </div>
        </div>
      </SurveyCard>
    </div>
  );
}
