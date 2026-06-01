import { useEffect, useState } from "react";
import { SurveyCard } from "@/polymet/components/survey-card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  ArrowLeftIcon,
  CheckCircle2Icon,
} from "lucide-react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  collectSurveyResponses,
  submitSurveyData,
  clearSurveyData,
} from "@/polymet/data/submission-utils";
import { useSurvey } from "@/context/survey-context";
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
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";
const OPEN_ENDED_QUESTION =
  "Are there any other attributes that would help measure how well someone represents you in a citizens' assembly, either on climate change or in general? Please share any suggestions.";

export function SurveyComplete() {
  const navigate = useNavigate();
  const location = useLocation();
  const { surveyData, isLoading, isCompleted, setCompleted } = useSurvey();
  const [submitted, setSubmitted] = useState(isCompleted || location.state?.justSubmitted);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showSubmitConfirmation, setShowSubmitConfirmation] = useState(false);
  const [openEndedResponse, setOpenEndedResponse] = useState(() => {
    if (typeof window === "undefined") return "";
    const saved = localStorage.getItem(ANSWERS_KEY);
    if (!saved) return "";

    try {
      const parsed = JSON.parse(saved);
      return parsed.openEndedResponse || "";
    } catch {
      return "";
    }
  });

  useEffect(() => {
    if (isCompleted) {
        setSubmitted(true);
    }
  }, [isCompleted]);

  if (isCompleted) {
    // If completed, we will show the submitted view below
  } else if (isLoading || !surveyData) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  const saveOpenEndedResponse = (value: string) => {
    const saved = localStorage.getItem(ANSWERS_KEY);
    let data = {};

    try {
      data = saved ? JSON.parse(saved) : {};
    } catch {
      data = {};
    }

    localStorage.setItem(
      ANSWERS_KEY,
      JSON.stringify({
        ...data,
        openEndedResponse: value,
      })
    );
  };

  const handleOpenEndedChange = (value: string) => {
    setOpenEndedResponse(value);
    saveOpenEndedResponse(value);
  };

  const buildCurrentSubmission = () => {
    if (!surveyData || isCompleted) return null;

    saveOpenEndedResponse(openEndedResponse);
    return collectSurveyResponses(surveyData);
  };

  const performSubmit = async () => {
    if (isSubmitting) return;

    const currentSubmission = buildCurrentSubmission();
    if (!currentSubmission) {
      alert(
        "We could not find your saved survey responses. Please go back and try again."
      );
      setShowSubmitConfirmation(false);
      return;
    }

    setIsSubmitting(true);
    try {
      // Submit the data
      const result = await submitSurveyData(currentSubmission);
      console.log("Survey submission result:", result);
      console.log("Full submission data:", currentSubmission);

      // Clear local storage after successful submission
      clearSurveyData();
      setSubmitted(true);
      setCompleted(true);
    } catch (error) {
      console.error("Submission error:", error);
      alert(
        "There was an error submitting your survey. Please try again."
      );
    } finally {
      setIsSubmitting(false);
      setShowSubmitConfirmation(false);
    }
  };

  if (!submitted && (!surveyData || isCompleted)) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <SurveyCard className="p-8">
          <div className="text-center space-y-4">
            <p className="text-muted-foreground">No survey data found.</p>
            <Link to="/">
              <Button>Return to Home</Button>
            </Link>
          </div>
        </SurveyCard>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-3xl space-y-6">
        {!submitted ? (
          <>
          <AlertDialog open={showSubmitConfirmation} onOpenChange={setShowSubmitConfirmation}>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Submit your survey?</AlertDialogTitle>
                <AlertDialogDescription>
                  You are about to finish the survey and submit your responses.
                  After submission, you will not be able to return to edit your
                  answers. If you would like to review anything, please go back
                  before submitting.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Go Back</AlertDialogCancel>
                <AlertDialogAction
                  onClick={(event) => {
                    event.preventDefault();
                    performSubmit();
                  }}
                  disabled={isSubmitting}
                >
                  {isSubmitting ? "Submitting..." : "Yes, Submit Survey"}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>

          <SurveyCard className="p-8">
            <div className="space-y-6">
              <div className="space-y-3">
                <p className="text-sm font-medium text-muted-foreground">
                  Final question
                </p>
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
                  <h1 className="text-2xl font-bold leading-tight">
                    {OPEN_ENDED_QUESTION}
                  </h1>
                  <TextToSpeechButton
                    text={OPEN_ENDED_QUESTION}
                    className="self-start"
                  />
                </div>
                <p className="text-sm text-muted-foreground">
                  This question is optional. You can leave it blank and submit
                  the survey.
                </p>
                <Textarea
                  id="open-ended-response"
                  value={openEndedResponse}
                  onChange={(event) => handleOpenEndedChange(event.target.value)}
                  placeholder="Type your answer here..."
                  className="min-h-[220px] resize-y text-base"
                />
              </div>

              <div className="flex flex-col sm:flex-row gap-3 justify-center">
                <Button variant="outline" onClick={() => navigate(-1)}>
                  <ArrowLeftIcon className="w-4 h-4 mr-2" />
                  Back
                </Button>
                <Button
                  size="lg"
                  onClick={() => setShowSubmitConfirmation(true)}
                  disabled={isSubmitting}
                  className="px-8"
                >
                  {isSubmitting ? "Submitting..." : "Submit Survey"}
                </Button>
              </div>
            </div>
          </SurveyCard>
          </>
        ) : (
          <SurveyCard className="p-8">
            <div className="text-center space-y-6">
              <div className="w-20 h-20 bg-green-500/10 rounded-full flex items-center justify-center mx-auto">
                <CheckCircle2Icon className="w-10 h-10 text-green-600 dark:text-green-500" />
              </div>

              <div className="space-y-3">
                <h1 className="text-3xl font-bold">Thank You!</h1>
                <p className="text-lg text-muted-foreground max-w-xl mx-auto">
                  Your responses have been successfully submitted. Thank you for
                  participating in this research on citizen assembly
                  representation.
                </p>
              </div>

              {/* <div className="bg-muted/50 border border-border rounded-lg p-6 max-w-xl mx-auto">
                <h3 className="font-semibold mb-2">What Happens Next?</h3>
                <p className="text-sm text-muted-foreground">
                  Your responses will be analyzed as part of our academic
                  research on how citizens prefer to be represented in citizen
                  assemblies. All data is anonymized and will be used solely for
                  research purposes.
                </p>
              </div> */}

              <div className="pt-4">
                <Link to="/">
                  <Button variant="outline">Return to Home</Button>
                </Link>
              </div>
            </div>
          </SurveyCard>
        )}

        <p className="text-center text-sm text-muted-foreground">
          Citizen Assembly Representation Survey • Academic Research
        </p>
      </div>
    </div>
  );
}
