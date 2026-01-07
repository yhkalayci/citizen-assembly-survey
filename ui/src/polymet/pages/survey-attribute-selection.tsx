import { useState, useEffect, useMemo } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { AttributeSelector } from "@/polymet/components/attribute-selector";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { useSurvey } from "@/context/survey-context";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { 
  shuffleArray, // Although you might not need this here, it's available
  usePermutedAttributes 
} from "@/hooks/usePermutation";
import { getVisibleDemographicQuestions, getTotalQuestionsCount, getTopicQuestionsCount } from "@/lib/survey-utils";
import { stripHtml } from "@/lib/utils";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyAttributeSelection() {
  const { sessionId } = useParams();
  const navigate = useNavigate();
  const { surveyData, isLoading } = useSurvey();
  const [selectedAttributes, setSelectedAttributes] = useState<string[]>([]);
  const currentSessionId = Number(sessionId) || 1;
  const sessionIndex = currentSessionId - 1;
  const topic = surveyData?.topics?.[sessionIndex];
  const attributeQuestion = topic?.attribute_selection_questions?.[0];
  const permutedAttributes = usePermutedAttributes(attributeQuestion?.options || [], topic?.short_name || 'default');

  // Helper to get user country from local storage
  const userCountry = useMemo(() => {
    if (typeof window === 'undefined') return null;
    const saved = localStorage.getItem(ANSWERS_KEY);
    if (!saved) return null;
    const parsed = JSON.parse(saved);
    const demographic_info = parsed.demographic_info || {};
    
    if (!surveyData || !surveyData["demographic info"]) return null;
    const allBackgroundQuestions = surveyData["demographic info"];
    const countryQuestion = allBackgroundQuestions.find(q => 
      q.question.toLowerCase().includes("country") || 
      q.question.toLowerCase().includes("residence")
    );
    if (!countryQuestion) return null;
    return demographic_info[countryQuestion.id];
  }, [surveyData]);

  useEffect(() => {
    if (!attributeQuestion) {
      setSelectedAttributes([]);
    return;
    }
    const saved = localStorage.getItem(ANSWERS_KEY);
    if (saved) {
      const data = JSON.parse(saved);
      const attributeSelection = data.attributeSelection || {};
      const attributes = attributeSelection[attributeQuestion.id];
      setSelectedAttributes(attributes || []);
    } else {
      setSelectedAttributes([]);
    }
  }, [sessionId, attributeQuestion]);

  // Skip if no questions found
  useEffect(() => {
    if (topic && !attributeQuestion) {
      const nextSessionId = Number(sessionId) + 1;
      const nextSession = surveyData.topics[currentSessionId - 1 + 1]; // Check if next topic exists
      if (nextSession) {
        navigate(`/instruction/${nextSessionId}`, { replace: true });
      } else {
        navigate("/complete", { replace: true });
      }
    }
  }, [topic, attributeQuestion, sessionId, surveyData, navigate]);

  if (isLoading || !surveyData) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }



  if (!topic) {
    return <div>Session not found</div>;
  }



  if (!attributeQuestion) {
    return <div className="min-h-screen flex items-center justify-center">Skipping section...</div>;
  }

  // Calculate progress
  const visibleDemographicCount = useMemo(() => {
      return getVisibleDemographicQuestions(surveyData?.["demographic info"] || [], userCountry).length;
  }, [surveyData, userCountry]);

  const previousSessionsQuestions = surveyData.topics.slice(0, sessionIndex).reduce((acc, t) => acc + getTopicQuestionsCount(t), 0);
  const binaryChoiceCount = topic.pairwise_questions.length;
  const ratingCount = topic.rating_questions.length;
  const rankingCount = topic.ranking_questions.length;

  const currentStep =
    visibleDemographicCount +
    previousSessionsQuestions +
    binaryChoiceCount +
    ratingCount +
    rankingCount + 1;
  
  const totalSteps = getTotalQuestionsCount(surveyData, userCountry);

  // Load saved answer


  // Save answer
  const handleSelectionChange = (attributes: string[]) => {
    if (!attributeQuestion) return;
    setSelectedAttributes(attributes);
    const saved = localStorage.getItem(ANSWERS_KEY);
    const data = saved ? JSON.parse(saved) : {};
    const updatedData = {
        demographic_info: data.demographic_info || {},
        rankings: data.rankings || {},
        binaryChoice: data.binaryChoice || {},
        ratings: data.ratings || {},
        attributeSelection: data.attributeSelection || {}
    };

    updatedData.attributeSelection[attributeQuestion.id] = attributes;

    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedData));
  };

  const maxSelection = 5; // Hardcoded for now as backend doesn't provide it

  const handleNext = () => {
    if (selectedAttributes.length !== maxSelection) return;
    navigate(getNextRoute());
  };

  const handleBack = () => {
    navigate(getPreviousRoute());
  };

  const getNextRoute = () => {
    const nextSessionId = Number(sessionId) + 1;
    const nextSession = surveyData.topics[currentSessionId - 1 + 1]; // Check if next topic exists
    if (nextSession) {
      return `/instruction/${nextSessionId}`;
    } else {
      return "/complete";
    }
  };

  const getPreviousRoute = () => {
    const rankingLastIndex = topic.ranking_questions.length - 1;
    return `/ranking/${sessionId}/${rankingLastIndex}`;
  };

  return (
    <div className="space-y-6">
      <SurveyProgress
        currentStep={currentStep}
        totalSteps={totalSteps}
      />

      <ScenarioSummary title={topic.short_name} summary={stripHtml(topic.description || "").substring(0, 100) + "..."} />

      <SurveyCard className="p-8">
        <div className="space-y-6">
          <div className="space-y-3">
            <h2 className="text-2xl font-bold">{attributeQuestion.text}</h2>
            <p className="text-muted-foreground">
              Select the top {maxSelection} most important attributes.
            </p>
          </div>

          <AttributeSelector
            attributes={permutedAttributes}
            selectedAttributes={selectedAttributes}
            maxSelection={maxSelection}
            onSelectionChange={handleSelectionChange}
          />

          <div className="space-y-3 pt-4">
            {selectedAttributes.length !== maxSelection && (
              <p className="text-sm text-muted-foreground text-center">
                Please select exactly {maxSelection}{" "}
                attributes to continue ({selectedAttributes.length}/
                {maxSelection} selected)
              </p>
            )}
            <div className="flex items-center justify-between">
              <Button variant="outline" size="lg" onClick={handleBack}>
                <ChevronLeftIcon className="w-4 h-4 mr-2" />
                Back
              </Button>
              <Button
                size="lg"
                disabled={
                  selectedAttributes.length !== maxSelection
                }
                onClick={handleNext}
              >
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
