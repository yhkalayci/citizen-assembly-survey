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
import {
  getTotalQuestionsCount,
  getTopicQuestionsCount,
  getVisibleDemographicQuestions,
} from "@/lib/survey-utils";
import { stripHtml } from "@/lib/utils";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyBinaryChoice() {
  const { sessionId, questionIndex } = useParams();
  const navigate = useNavigate();
  const { surveyData, isLoading, fixedPermutedAttributes } = useSurvey();
  const [selectedChoice, setSelectedChoice] = useState<string | null>(null);

  const currentSessionId = Number(sessionId) || 1;
  const sessionIndex = currentSessionId - 1;
  const topic = surveyData?.topics?.[sessionIndex];
  const currentQuestionIndex = Number(questionIndex) || 0;
  const currentQuestion = topic?.pairwise_questions?.[currentQuestionIndex];

  // --- UK-ONLY ATTRIBUTE FILTER ---
  const { filteredAttributes, visibleDemographicCount } = useMemo(() => {
    if (!surveyData || !fixedPermutedAttributes) {
      return { filteredAttributes: [], visibleDemographicCount: 0 };
    }

    // Attributes that actually exist on this topic's candidates
    let validTopicAttributes: string[] = [];
    if (topic) {
      const sampleCandidate =
        topic.pairwise_questions?.[0]?.candidate1 ||
        topic.rating_questions?.[0]?.candidate ||
        topic.ranking_questions?.[0]?.candidates?.[0];
      if (sampleCandidate) {
        validTopicAttributes = Object.keys(sampleCandidate);
      }
    }

    const isClimateTopic = topic?.short_name?.includes("Climate") ?? false;

    const filtered = fixedPermutedAttributes.filter((attr) => {
      // Must exist on this topic's candidates
      if (validTopicAttributes.length > 0 && !validTopicAttributes.includes(attr)) {
        return false;
      }

      const name = attr.toLowerCase();

      // UK-only: drop Australia- and Other-tagged attributes
      if (name.includes("australia")) return false;
      if (name.includes("other")) return false;

      // Don't display the country-of-residence attribute on cards
      if (name.includes("country of residence")) return false;

      // Climate concern only on Climate topic
      if (name.includes("climate concern")) {
        return isClimateTopic;
      }

      // Political attributes: hidden on Climate topic; "political spectrum"
      // was the non-UK/AU variant, so always hide it for UK-only mode
      if (name.includes("political")) {
        if (isClimateTopic) return false;
        if (name.includes("political spectrum")) return false;
      }

      return true;
    });

    const visibleDemographics = getVisibleDemographicQuestions(
      surveyData["demographic info"] || []
    );

    return {
      filteredAttributes: filtered,
      visibleDemographicCount: visibleDemographics.length,
    };
  }, [surveyData, fixedPermutedAttributes, topic]);
  // -------------------------------------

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

  useEffect(() => {
    if (topic && !currentQuestion) {
      navigate(`/rating/${sessionId}/0`, { replace: true });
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

  const totalQuestions = topic.pairwise_questions.length;

  const previousSessionsQuestions = surveyData.topics
    .slice(0, sessionIndex)
    .reduce((acc, t) => acc + getTopicQuestionsCount(t), 0);

  const previousPairwiseQuestionsCount = surveyData.topics
    .slice(0, sessionIndex)
    .reduce((acc, t) => acc + (t.pairwise_questions?.length || 0), 0);

  const currentStep =
    visibleDemographicCount + previousSessionsQuestions + currentQuestionIndex + 1;
  const totalSteps = getTotalQuestionsCount(surveyData);

  const getCandidateName = (index: number) =>
    `Candidate ${String.fromCharCode(65 + index)}`;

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

  const handleNext = () => {
    if (!selectedChoice) return;
    if (currentQuestionIndex < totalQuestions - 1) {
      navigate(`/binary-choice/${sessionId}/${currentQuestionIndex + 1}`);
    } else {
      navigate("/complete");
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
            <div className="flex items-start gap-2">
              <h2 className="text-2xl font-bold flex-1">
                Which person do you feel would better represent you, as someone who shares a similar background, experiences, and concerns?
              </h2>
              <TextToSpeechButton
                text="Which person do you feel would better represent you, as someone who shares a similar background, experiences and concerns?"
                className="mt-1"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-stretch">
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
                isSelected={selectedChoice === currentQuestion.candidate1.id}
                backgroundColor="#DCCCE6"
                onClick={() => handleSelection(currentQuestion.candidate1.id)}
                displayName={getCandidateName(
                  (previousPairwiseQuestionsCount + currentQuestionIndex) * 2
                )}
              />
            </div>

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
                disabled={!selectedChoice}
                onClick={handleNext}
                className="transition-all duration-300 px-10"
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