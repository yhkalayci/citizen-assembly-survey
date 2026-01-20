import { useState, useEffect, useCallback, useMemo } from "react";
import { useParams, Link, useNavigate } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { RankingGrid } from "@/polymet/components/ranking-grid";
import { ScenarioSummary } from "@/polymet/components/scenario-summary";
import { Button } from "@/components/ui/button";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";
import { useSurvey } from "@/context/survey-context";
import { getTotalQuestionsCount, getTopicQuestionsCount } from "@/lib/survey-utils";
import { stripHtml } from "@/lib/utils";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { CheckCircle2Icon } from "lucide-react";
import {
  collectSurveyResponses,
  submitSurveyData,
  clearSurveyData,
} from "@/polymet/data/submission-utils";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyRanking() {
  const { sessionId, questionIndex } = useParams<{
    sessionId: string;
    questionIndex: string;
  }>();
  const navigate = useNavigate();
  const { surveyData,isLoading,fixedPermutedAttributes } = useSurvey();
  const currentSessionId = parseInt(sessionId || "1");
  const currentQuestionIndex = parseInt(questionIndex || "0");
  const sessionIndex = currentSessionId - 1;

  const [showCompleteWarning, setShowCompleteWarning] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const topic = surveyData?.topics?.[sessionIndex];

  const { filteredAttributes, userCountry, visibleDemographicCount } = useMemo(() => {
      if (!surveyData || !fixedPermutedAttributes) {
        return { filteredAttributes: [], visibleDemographicCount: 0 };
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
      const userCountry = countryId ? demographics[countryId] : null;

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

        if (name.includes("political")){
          if(topic?.short_name.includes("Climate")){
            return false;
          }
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

  const updateResponses = useCallback(
    (updater: (previous: any) => any) => {
      setResponses((previous: any) => {
        const next = updater(previous);
        localStorage.setItem(ANSWERS_KEY, JSON.stringify(next));
        return next;
      });
    },
    []
  );
    
  const currentQuestion = topic?.ranking_questions?.[currentQuestionIndex];
  const candidates = currentQuestion?.candidates || [];
  
  const currentRanking = currentQuestion
    ? responses.rankings?.[currentQuestion.id]
    : undefined;
  const hasRanking = Array.isArray(currentRanking) && currentRanking.length > 0;
  
    useEffect(() => {
    if (!currentQuestion) return;

    const defaultRanking = (currentQuestion.candidates || [])
      .map((candidate) => candidate.id)
      .filter((id): id is string => Boolean(id));

    if (defaultRanking.length === 0) return;

    const existingRanking = responses.rankings?.[currentQuestion.id];
    if (Array.isArray(existingRanking) && existingRanking.length > 0) {
      return;
    }

    updateResponses((previous: any) => ({
      ...previous,
      rankings: {
        ...previous.rankings,
        [currentQuestion.id]: defaultRanking,
      },
    }));
  }, [currentQuestion, responses.rankings, updateResponses]);

  // Skip if no questions found
  useEffect(() => {
    if (topic && !currentQuestion) {
      navigate(`/attribute-selection/${currentSessionId}`, { replace: true });
    }
  }, [topic, currentQuestion, currentSessionId, navigate]);

  if (isLoading || !surveyData || !surveyData.topics) {
      return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }




  const handleRankingChange = (ranking: string[]) => {
    if (!currentQuestion) return;

    updateResponses((previous: any) => ({
      ...previous,
      rankings: {
        ...previous.rankings,
        [currentQuestion.id]: ranking,
      },
    }));
  };

  const isLastStep = useMemo(() => {
    if (!topic || !surveyData || !surveyData.topics) return false;
    
    const isLastQuestionInTopic = currentQuestionIndex === (topic.ranking_questions?.length || 0) - 1;
    const hasAttributeSelection = (topic.attribute_selection_questions?.length || 0) > 0;
    const nextSession = surveyData.topics[currentSessionId - 1 + 1];

    return isLastQuestionInTopic && !hasAttributeSelection && !nextSession;
  }, [topic, currentQuestionIndex, surveyData, currentSessionId]);

  const performSubmission = async () => {
    if (!surveyData) return;
    setIsSubmitting(true);
    
    try {
      const submission = collectSurveyResponses(surveyData);
      if (submission) {
        await submitSurveyData(submission);
        clearSurveyData();
        navigate("/complete", { state: { justSubmitted: true } });
      } else {
         console.error("Failed to collect submission data");
         navigate("/complete");
      }
    } catch (error) {
      console.error("Submission error:", error);
      alert("There was an error submitting your survey. Please try again.");
    } finally {
      setIsSubmitting(false);
      setShowCompleteWarning(false);
    }
  };

  const handleNext = () => {
    if (!hasRanking) return;
    
    if (isLastStep) {
      setShowCompleteWarning(true);
    } else {
      navigate(getNextRoute());
    }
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
      // Go back to last rating question if exists
      if (topic?.rating_questions && topic.rating_questions.length > 0) {
        return `/rating/${currentSessionId}/${topic.rating_questions.length - 1}`;
      }
      
      // Else go to last binary choice question if exists
      if (topic?.pairwise_questions && topic.pairwise_questions.length > 0) {
        return `/binary-choice/${currentSessionId}/${topic.pairwise_questions.length - 1}`;
      }

      // Else go to instruction
      return `/instruction/${currentSessionId}`;
    }
  };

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

  if (!currentQuestion) {
    return <div className="min-h-screen flex items-center justify-center">Skipping section...</div>;
  }

  // Calculate step
  const previousSessionsQuestions = surveyData.topics.slice(0, sessionIndex).reduce((acc, t) => acc + getTopicQuestionsCount(t), 0);
  const binaryChoiceCount = topic.pairwise_questions?.length || 0;
  const ratingCount = topic.rating_questions?.length || 0;

  const currentStep =
    visibleDemographicCount +
    previousSessionsQuestions +
    binaryChoiceCount +
    ratingCount +
    currentQuestionIndex + 1;

  const totalSteps = getTotalQuestionsCount(surveyData, userCountry);

  return (
    <div className="min-h-screen p-6">
      <div className="w-full max-w-6xl mx-auto space-y-6">
        <AlertDialog open={showCompleteWarning} onOpenChange={setShowCompleteWarning}>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Complete Survey?</AlertDialogTitle>
              <AlertDialogDescription>
                You are about to complete the survey. After pressing <b>Submit</b>, you will no longer be able to edit your responses. If you prefer, please go back to review or change your answers.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Go Back</AlertDialogCancel>
              <AlertDialogAction onClick={(e) => {
                e.preventDefault();
                performSubmission();
              }}>
                {isSubmitting ? "Submitting..." : "Submit"}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>

        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <ScenarioSummary
          title={topic.short_name}
          summary={stripHtml(topic.description || "").substring(0, 100) + "..."}
          fullDescription={topic.description || ""}
        />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-4">
              <div className="flex items-start gap-2">
                <h2 className="text-2xl font-semibold flex-1">
                 Please rank the people below by how well they would represent you, based on similar background, experiences and concerns.
                </h2>
                <TextToSpeechButton text="Please rank the people below by how well they would represent you, based on similar background, experiences and concerns. A rank of 1 means the person represents you best, and a rank of 5 means the person represents you least." className="mt-1" />
              </div>
              <div className="bg-muted/50 border border-border rounded-lg p-4">
                <p className="text text-muted-foreground">
                  A rank of 1 means the person represents you best, and a rank of 5 means the person represents you least.
                </p>
              </div>
            </div>
            <RankingGrid
              candidates={candidates}
              attributes={filteredAttributes}
              userCountry = {userCountry}
              question="Which of the following candidates' point of view might be most important for the work of the Citizens' Assembly?"
              instructions="A rank of 1 means the person represents you best, and a rank of 5 means the person represents you least."
              initialRanking={responses.rankings?.[currentQuestion.id]}
              onRankingChange={handleRankingChange}
              showHeader={false}
            />

            <div className="space-y-3 pt-4 border-t border-border">
              {!hasRanking && (
                <p className="text-sm text-muted-foreground text-center">
                  Please drag and drop to rank the candidates before continuing
                </p>
              )}
              <div className="flex justify-between">
                <Button variant="outline" size="lg" onClick={handleBack}>
                  Back 
                </Button>
                <Button
                  disabled={!hasRanking}
                  size="lg"
                  onClick={handleNext}
                >
                  {isLastStep ? (
                    <>
                      Finish Survey
                      <CheckCircle2Icon className="w-4 h-4 ml-2" />
                    </>
                  ) : (
                    "Next"
                  )}
                </Button>
              </div>
            </div>
          </div>
        </SurveyCard>
      </div>
    </div>
  );
}
