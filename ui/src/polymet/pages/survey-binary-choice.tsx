import { useState, useEffect, useMemo } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { BinaryChoiceCard } from "@/polymet/components/binary-choice-card";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";
import { useSurvey } from "@/context/survey-context";
import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import { getTotalQuestionsCount, getTopicQuestionsCount } from "@/lib/survey-utils";
import { stripHtml } from "@/lib/utils";
import {
  collectSurveyResponses,
  submitSurveyData,
  clearSurveyData,
} from "@/polymet/data/submission-utils";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyBinaryChoice() {
  const { sessionId, questionIndex } = useParams();
  const navigate = useNavigate();
  const { surveyData, isLoading, fixedPermutedAttributes } = useSurvey();
  const [selectedChoice, setSelectedChoice] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const currentSessionId = Number(sessionId) || 1;
  const sessionIndex = currentSessionId - 1;
  const topic = surveyData?.topics?.[sessionIndex];
  const currentQuestionIndex = Number(questionIndex) || 0;
  const currentQuestion = topic?.pairwise_questions?.[currentQuestionIndex];

  // --- NEW LOGIC: FILTERING ATTRIBUTES BY COUNTRY ---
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
    // We look at the first candidate of the current topic (if available) to see what attributes it has.
    // This handles the topic-specific attribute filtering (like Climate Concern).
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
      const isCountryOfResidence = name.includes("country of residence")

      if (name.includes("political spectrum")) {
        if (userCountry === "UK" || userCountry === "Australia") {
            return false;
        }
      }
        if (name.includes("climate concern")) {
          if(topic?.short_name.includes("Climate")) {
            return true;
          }
          return false;
        }
      if (isUKAttr) return userCountry === "UK";
      if (isAUAttr) return userCountry === "Australia";
      if (isOtherQuestion) {
      return userCountry !== null && 
             userCountry !== "UK" && 
             userCountry !== "Australia";
      }
      
      if (isCountryOfResidence){
        return false;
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
  // ---------------------------------------------------
  const hasSelection = selectedChoice !== null;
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
    }
  }, [sessionId, questionIndex, currentQuestion]);

  // Skip if no questions found
  useEffect(() => {
    if (topic && !currentQuestion) {
      if (topic.rating_questions?.length) {
        navigate(`/rating/${sessionId}/0`, { replace: true });
      } else if (topic.ranking_questions?.length) {
        navigate(`/ranking/${sessionId}/0`, { replace: true });
      } else if (topic.attribute_selection_questions?.length) {
        navigate(`/attribute-selection/${sessionId}`, { replace: true });
      } else {
        const nextSessionId = Number(sessionId) + 1;
        const nextSession = surveyData?.topics?.[sessionIndex + 1];
        navigate(nextSession ? `/instruction/${nextSessionId}` : "/complete", { replace: true });
      }
    }
  }, [topic, currentQuestion, sessionId, surveyData, sessionIndex, navigate]);

  if (isLoading || !surveyData) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  if (!topic) {
    return <div>Session not found</div>;
  }

  if (!currentQuestion) {
    return <div className="min-h-screen flex items-center justify-center">Skipping section...</div>;
  }

  const totalQuestions = topic.pairwise_questions.length;

  // Calculate progress using the visible demographic count
  const previousSessionsQuestions = surveyData.topics
    .slice(0, sessionIndex)
    .reduce((acc, t) => acc + getTopicQuestionsCount(t), 0);

  const previousPairwiseQuestionsCount = surveyData.topics
    .slice(0, sessionIndex)
    .reduce((acc, t) => acc + (t.pairwise_questions?.length || 0), 0);

  const currentStep =
    visibleDemographicCount + previousSessionsQuestions + currentQuestionIndex + 1;
  const totalSteps = getTotalQuestionsCount(surveyData, userCountry);

  const getCandidateName = (index: number) => {
    return `Candidate ${String.fromCharCode(65 + index)}`;
  };

  const handleSelection = (candidateId: string) => {
    setSelectedChoice(candidateId);
    const saved = localStorage.getItem(ANSWERS_KEY);
    const data = saved ? JSON.parse(saved) : {};
    
    const updatedData = {
      ...data,
      binaryChoice: {
        ...(data.binaryChoice || {}),
        [currentQuestion.id]: candidateId,
      },
    };

    localStorage.setItem(ANSWERS_KEY, JSON.stringify(updatedData));
  };

  const handleNext = async () => {
    if (!selectedChoice) return;
    if (currentQuestionIndex < totalQuestions - 1) {
      navigate(`/binary-choice/${sessionId}/${currentQuestionIndex + 1}`);
    } else {
      if (topic.rating_questions?.length) {
        navigate(`/rating/${sessionId}/0`);
        return;
      }

      if (topic.ranking_questions?.length) {
        navigate(`/ranking/${sessionId}/0`);
        return;
      }

      if (topic.attribute_selection_questions?.length) {
        navigate(`/attribute-selection/${sessionId}`);
        return;
      }

      const nextSessionId = Number(sessionId) + 1;
      const nextSession = surveyData.topics[sessionIndex + 1];
      if (nextSession) {
        navigate(`/instruction/${nextSessionId}`);
        return;
      }

      setIsSubmitting(true);
      try {
        const submission = collectSurveyResponses(surveyData);
        if (submission) {
          await submitSurveyData(submission);
          clearSurveyData();
          navigate("/complete", { state: { justSubmitted: true } });
        } else {
          navigate("/complete");
        }
      } catch (error) {
        console.error("Submission error:", error);
        alert("There was an error submitting your survey. Please try again.");
      } finally {
        setIsSubmitting(false);
      }
    }
  };

  const handleBack = () => {
    if (currentQuestionIndex > 0) {
      navigate(`/binary-choice/${sessionId}/${currentQuestionIndex - 1}`);
    } else {
      navigate(`/instruction/${sessionId}`);
    }
  };

return (
    <div className="space-y-6">
      <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

      <ScenarioSummary 
        title={topic.short_name} 
        summary={stripHtml(topic.description || "").substring(0, 100) + "..."} 
        fullDescription={topic.description || ""}
      />

      <SurveyCard className="p-8">
        <div className="space-y-6">
          <div className="space-y-2">
            {/* <p className="text-sm text-muted-foreground">
              Question {currentQuestionIndex + 1} of {totalQuestions}
            </p> */}
            <div className="flex items-start gap-2">
              <h2 className="text-2xl font-bold flex-1">
                Which person do you feel would better represent you, as someone who shares a similar background, experiences, and concerns?
              </h2>
              <TextToSpeechButton text="Which person do you feel would better represent you, as someone who shares a similar background, experiences and concerns?" className="mt-1" />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-stretch">
            {/* CANDIDATE 1 CONTAINER */}
            <div 
              className={`transition-all duration-500 ease-in-out transform ${
                selectedChoice === currentQuestion.candidate1.id 
                  ? "z-10 scale-[1.03] opacity-100 shadow-2xl ring-2 ring-primary rounded-xl" 
                  : hasSelection 
                    ? "opacity-40 grayscale-[0.6] scale-[0.97] blur-[0.5px]" 
                    : "opacity-100"
              }`}
            >
              <BinaryChoiceCard
                candidate={currentQuestion.candidate1}
                attributes={filteredAttributes}
                userCountry={userCountry}
                isSelected={selectedChoice === currentQuestion.candidate1.id}
                backgroundColor="#DCCCE6"
                onClick={() => handleSelection(currentQuestion.candidate1.id)}
                displayName={getCandidateName(
                  (previousPairwiseQuestionsCount + currentQuestionIndex) * 2
                )}
              />
            </div>

            {/* CANDIDATE 2 CONTAINER */}
            <div 
              className={`transition-all duration-500 ease-in-out transform ${
                selectedChoice === currentQuestion.candidate2.id 
                  ? "z-10 scale-[1.03] opacity-100 shadow-2xl ring-2 ring-primary rounded-xl" 
                  : hasSelection 
                    ? "opacity-40 grayscale-[0.6] scale-[0.97] blur-[0.5px]" 
                    : "opacity-100"
              }`}
            >
              <BinaryChoiceCard
                candidate={currentQuestion.candidate2}
                attributes={filteredAttributes}
                userCountry={userCountry}
                isSelected={selectedChoice === currentQuestion.candidate2.id}
                backgroundColor="#E6D8CC"
                onClick={() => handleSelection(currentQuestion.candidate2.id)}
                displayName={getCandidateName(
                  (previousPairwiseQuestionsCount + currentQuestionIndex) * 2 + 1
                )}
              />
            </div>
          </div>

          <div className="space-y-3 pt-4">
            {!selectedChoice && (
              <p className="text-sm text-primary font-medium text-center animate-pulse">
                Please select one person to continue
              </p>
            )}
            <div className="flex items-center justify-between">
              <Button variant="outline" size="lg" onClick={handleBack}>
                <ChevronLeftIcon className="w-4 h-4 mr-2" />
                Back
              </Button>
              <Button 
                size="lg" 
                disabled={!selectedChoice || isSubmitting} 
                onClick={handleNext}
                className="transition-all duration-300 px-10"
              >
                {isSubmitting ? "Submitting..." : "Next"}
                <ChevronRightIcon className="w-4 h-4 ml-2" />
              </Button>
            </div>
          </div>
        </div>
      </SurveyCard>
    </div>
  );
}
