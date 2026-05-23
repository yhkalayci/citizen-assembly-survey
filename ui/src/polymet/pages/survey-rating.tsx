import { useState, useEffect, useMemo } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { RatingScale } from "@/polymet/components/rating-scale";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";
import { useSurvey } from "@/context/survey-context";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { 
  shuffleArray, // Although you might not need this here, it's available
  usePermutedAttributes 
} from "@/hooks/usePermutation";
import { getTotalQuestionsCount, getTopicQuestionsCount } from "@/lib/survey-utils";
import { stripHtml } from "@/lib/utils";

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
  const { surveyData, isLoading, fixedPermutedAttributes } = useSurvey();
  const [selectedRating, setSelectedRating] = useState<number | null>(null);
  const currentSessionId = Number(sessionId) || 1;
  const sessionIndex = currentSessionId - 1;
  const topic = surveyData?.topics?.[sessionIndex];
  const currentQuestionIndex = Number(questionIndex) || 0;
  const currentQuestion = topic?.rating_questions[currentQuestionIndex];

  const { filteredAttributes, userCountry, visibleDemographicCount } = useMemo(() => {
      if (!surveyData || !fixedPermutedAttributes) {
        return { filteredAttributes: [], userCountry: "UK", visibleDemographicCount: 0 };
      }
  
      // 1. Get the country selection from localStorage
      const saved = typeof window !== 'undefined' ? localStorage.getItem(ANSWERS_KEY) : null;
      const parsed = saved ? JSON.parse(saved) : {};
      const demographics = parsed.demographic_info || {};
  
      const allDemographics = surveyData["demographic info"] || [];
      
      // Find the Country Question ID dynamically
      const countryQ = allDemographics.find(q => 
        q.question.toLowerCase().includes("country") || 
        q.question.toLowerCase().includes("residence")
      );
      const countryId = countryQ?.id;
      const userCountry = countryId ? demographics[countryId] || "UK" : "UK";

      // Get valid attributes for this topic
      let validTopicAttributes: string[] = [];
      if (topic) {
          const sampleCandidate = topic.pairwise_questions?.[0]?.candidate1 
                               || topic.rating_questions?.[0]?.candidate
                               || topic.ranking_questions?.[0]?.candidates?.[0];
          if (sampleCandidate) {
              validTopicAttributes = Object.keys(sampleCandidate);
          }
      }
  
      // 2. Filter attributes (Fields) based on country tags in attr.name
      const filtered = fixedPermutedAttributes.filter(attr => {
        // Check if attribute belongs to the current topic's candidates
        if (validTopicAttributes.length > 0 && !validTopicAttributes.includes(attr)) {
            return false;
        }

        const name = attr.toLowerCase();
        const isUKAttr = name.includes("uk") || name.includes("united kingdom");
        const isAUAttr = name.includes("australia") || name.includes("au");
        const isOtherQuestion = name.includes("other")
  
        if (isUKAttr) return userCountry === "UK";
        if (isAUAttr) return userCountry === "Australia";
        if (isOtherQuestion) {
        return userCountry !== null && 
               userCountry !== "UK" && 
               userCountry !== "Australia";
        }
        
        // Generic attributes (no country tag) are shown to everyone
        return true;
      });
  
      // 3. Recalculate visible demographic count for accurate progress bar
      const visibleDemographics = allDemographics.filter(q => {
        if (q.name.includes("UK")) return userCountry === "UK";
        if (q.name.includes("Australia")) return userCountry === "Australia";
        if (q.name.includes("Other")) {
            return userCountry !== null && userCountry !== "UK" && userCountry !== "Australia";
        }
        return true;
      });
  
      return { 
        filteredAttributes: filtered, 
        userCountry: userCountry,
        visibleDemographicCount: visibleDemographics.length 
      };
    }, [surveyData, fixedPermutedAttributes, topic]);
  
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

  // Skip if no questions found
  useEffect(() => {
    if (topic && !currentQuestion) {
      navigate(`/ranking/${sessionId}/0`, { replace: true });
    }
  }, [topic, currentQuestion, sessionId, navigate]);

  if (isLoading || !surveyData) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }



  if (!topic) {
    return <div>Session not found</div>;
  }

    
  if (!currentQuestion) {
    return <div className="min-h-screen flex items-center justify-center">Skipping section...</div>;
  }

  const totalQuestions = topic.rating_questions.length;

  // Calculate progress
  const previousSessionsQuestions = surveyData.topics.slice(0, sessionIndex).reduce((acc, t) => acc + getTopicQuestionsCount(t), 0);
  const binaryChoiceCount = topic.pairwise_questions.length;
  
  const currentStep =
    visibleDemographicCount +
    previousSessionsQuestions +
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
      // Go back to last binary choice question if exists
      if (topic?.pairwise_questions && topic.pairwise_questions.length > 0) {
        return `/binary-choice/${sessionId}/${topic.pairwise_questions.length - 1}`;
      }
      
      // Else go to instruction
      return `/instruction/${sessionId}`;
    }
  };




  // The backend returns `options` for rating scale, often [1, 2, 3, 4, 5].
  // The component expects strings? Let's check RatingScale usage.
  // The original code had `scale: ["Not at all", ...]`
  // The backend returns `options: [1, 2, 3, 4, 5]`.
  // I might need to map these numbers to labels or update RatingScale to handle numbers or strings.
  // For now, let's pass what backend gives, but as string if needed.
  // Actually, let's assume 1-5 maps to standard labels or we just show numbers.
  
  const totalSteps = getTotalQuestionsCount(surveyData, userCountry);

  return (
    <div className="space-y-6">
      <SurveyProgress
        currentStep={currentStep}
        totalSteps={totalSteps}
      />

      <ScenarioSummary 
        title={topic.short_name} 
        summary={stripHtml(topic.description || "").substring(0, 100) + "..."}
        fullDescription={topic.description || ""}
      />

      <SurveyCard className="p-8">
        <div className="space-y-6">
          <div className="space-y-2">
            <p className="text-sm text-muted-foreground">
              Question {currentQuestionIndex + 1} of {totalQuestions}
            </p>
            <div className="flex items-start gap-2">
              <h2 className="text-2xl font-bold flex-1">How well does this candidate represent you?</h2>
              <TextToSpeechButton text="How well does this candidate represent you?" className="mt-1" />
            </div>
          </div>

          <RatingScale
            candidate={currentQuestion.candidate}
            attributes={filteredAttributes}
            userCountry={userCountry}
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
