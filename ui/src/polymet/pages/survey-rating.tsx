import { useState, useEffect } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { RatingScale } from "@/polymet/components/rating-scale";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { useSurvey } from "@/context/survey-context";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { 
  shuffleArray, // Although you might not need this here, it's available
  usePermutedAttributes 
} from "@/hooks/usePermutation";

// Define the types
type ScaleKey = '1' | '2' | '3' | '4' | '5';
type DescriptiveMap = Record<ScaleKey, string>;
type InputScaleValue = string|number;


const DESCRIPTIVE_MAP: DescriptiveMap = {
  '1': "Not at all",
  '2': "Weakly",
  '3': "Somehow",
  '4': "Mostly",
  '5': "Strongly"
};

function getScaleDescription(scaleValue: InputScaleValue): string {
  const description = DESCRIPTIVE_MAP[scaleValue as ScaleKey];
  
  if (description) {
    return description;
  } else {
    return "Invalid scale value";
  }
}


const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyRating() {
  const { sessionId, questionIndex } = useParams();
  const navigate = useNavigate();
  const { surveyData, isLoading } = useSurvey();
  const [selectedRating, setSelectedRating] = useState<number | null>(null);
  const currentSessionId = Number(sessionId) || 1;
  const sessionIndex = currentSessionId - 1;
  const topic = surveyData?.topics?.[sessionIndex];
  const currentQuestionIndex = Number(questionIndex) || 0;
  const currentQuestion = topic?.rating_questions[currentQuestionIndex];
  const attributes = currentQuestion 
      ? Object.keys(currentQuestion?.candidate).filter(k => k !== 'id')
      : []; 
  
  // C. This hook MUST be called UNCONDITIONALLY here.
  const permutedAttributes = usePermutedAttributes(attributes, topic?.short_name || 'default');
  
  useEffect(() => {
    if (!currentQuestion) {
    setSelectedRating(null);
    return;
    }
    const saved = localStorage.getItem(ANSWERS_KEY);
    if (saved && currentQuestion) {
      const data = JSON.parse(saved);
      const ratings = data.ratings || {};
      const rating = ratings[currentQuestion.id];
      setSelectedRating(rating || null);
    } else {
      setSelectedRating(null);
      }
  }, [sessionId, questionIndex, currentQuestion]);

  if (isLoading || !surveyData) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }



  if (!topic) {
    return <div>Session not found</div>;
  }

    
  if (!currentQuestion) {
    return <div>Question not found</div>;
  }

  const totalQuestions = topic.rating_questions.length;

  // Calculate progress
  const backgroundQuestionsCount = surveyData["demographic info"].length;
  const previousSessionsQuestions = sessionIndex * 14;
  const binaryChoiceCount = topic.pairwise_questions.length;
  
  const currentStep =
    backgroundQuestionsCount +
    previousSessionsQuestions +
    //1 + // Instruction
    binaryChoiceCount +
    currentQuestionIndex +
    1;

  // Load saved answer


  // Save answer
  const handleRatingChange = (rating: number) => {
    if (!currentQuestion) return;
    setSelectedRating(rating);
    const saved = localStorage.getItem(ANSWERS_KEY);
    const data = saved ? JSON.parse(saved) : {};
    const updatedData = {
        demographic_info: data.demographic_info || {},
        rankings: data.rankings || {},
        binaryChoice: data.binaryChoice || {},
        ratings: data.ratings || {},
        attributeSelection: data.attributeSelection || {}
    };

    updatedData.ratings[currentQuestion.id] = rating;

    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedData));
  };

  const handleNext = () => {
    if (!selectedRating) return;
    navigate(getNextRoute());
  };

  const handleBack = () => {
    navigate(getPreviousRoute());
  };

  const getNextRoute = () => {
    if (currentQuestionIndex < totalQuestions - 1) {
      return `/rating/${sessionId}/${currentQuestionIndex + 1}`;
    } else {
      return `/ranking/${sessionId}/0`;
    }
  };

  const getPreviousRoute = () => {
    if (currentQuestionIndex > 0) {
      return `/rating/${sessionId}/${currentQuestionIndex - 1}`;
    } else {
      const binaryChoiceLastIndex = topic.pairwise_questions.length - 1;
      return `/binary-choice/${sessionId}/${binaryChoiceLastIndex}`;
    }
  };




  // The backend returns `options` for rating scale, often [1, 2, 3, 4, 5].
  // The component expects strings? Let's check RatingScale usage.
  // The original code had `scale: ["Not at all", ...]`
  // The backend returns `options: [1, 2, 3, 4, 5]`.
  // I might need to map these numbers to labels or update RatingScale to handle numbers or strings.
  // For now, let's pass what backend gives, but as string if needed.
  // Actually, let's assume 1-5 maps to standard labels or we just show numbers.
  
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
            <h2 className="text-2xl font-bold">How well does this candidate represent you?</h2>
          </div>

          <RatingScale
            candidate={currentQuestion.candidate}
            attributes={permutedAttributes}
            scale={currentQuestion.options.map(getScaleDescription)} // Converting to string just in case
            selectedRating={selectedRating}
            onRatingChange={handleRatingChange}
          />

          <div className="space-y-3 pt-4">
            {!selectedRating && (
              <p className="text-sm text-muted-foreground text-center">
                Please select a rating to continue
              </p>
            )}
            <div className="flex items-center justify-between">
              <Button variant="outline" size="lg" onClick={handleBack}>
                <ChevronLeftIcon className="w-4 h-4 mr-2" />
                Back
              </Button>
              <Button size="lg" disabled={!selectedRating} onClick={handleNext}>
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
