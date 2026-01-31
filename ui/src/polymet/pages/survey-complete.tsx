import { useEffect, useState, useMemo } from "react";
import { SurveyCard } from "@/polymet/components/survey-card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ArrowLeftIcon,
  CheckCircle2Icon,
  DownloadIcon,
  FileJsonIcon,
} from "lucide-react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  collectSurveyResponses,
  submitSurveyData,
  downloadSubmissionData,
  clearSurveyData,
} from "@/polymet/data/submission-utils";
import { useSurvey } from "@/context/survey-context";
import { enterLottery } from "@/lib/api";

export function SurveyComplete() {
  const navigate = useNavigate();
  const location = useLocation();
  const { surveyData, isLoading, isCompleted, browserId, setCompleted } = useSurvey();
  const [submitted, setSubmitted] = useState(isCompleted || location.state?.justSubmitted);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Lottery state
  const [lotteryEmail, setLotteryEmail] = useState("");
  const [lotteryCountry, setLotteryCountry] = useState("");
  const [isLotterySubmitting, setIsLotterySubmitting] = useState(false);
  const [lotterySubmitted, setLotterySubmitted] = useState(() => {
    return localStorage.getItem("lottery_joined") === "true";
  });

  const submission = useMemo(() => {
    if (isCompleted) return null;
    if (surveyData) {
        return collectSurveyResponses(surveyData);
    }
    return null;
  }, [surveyData, isCompleted]);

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

  const handleSubmit = async () => {
    if (!submission || isSubmitting) return;

    setIsSubmitting(true);
    try {
      // Submit the data
      const result = await submitSurveyData(submission);
      console.log("Survey submission result:", result);
      console.log("Full submission data:", submission);

      // Clear local storage after successful submission
      clearSurveyData();
      setSubmitted(true);
      setCompleted(true);
    } catch (error) {
      console.error("Submission error:", error);
      alert(
        "There was an error submitting your survey. Please try downloading your responses instead."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDownload = () => {
    if (!submission) return;
    downloadSubmissionData(submission);
  };

  const handleLotterySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!lotteryEmail || !lotteryCountry || !browserId) return;
    
    setIsLotterySubmitting(true);
    try {
        await enterLottery(lotteryEmail, lotteryCountry, browserId);
        localStorage.setItem("lottery_joined", "true");
        setLotterySubmitted(true);
    } catch (error) {
        console.error("Lottery submission error:", error);
        alert("Failed to enter lottery. Please try again.");
    } finally {
        setIsLotterySubmitting(false);
    }
  };

  if (!submitted && !submission) {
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

  // Calculate summary stats only if we have submission data
  let backgroundCount = 0;
  let topicKeys: string[] = [];
  let sessionCount = 0;
  let totalBinaryChoice = 0;
  let totalRatings = 0;
  let totalRankings = 0;
  let totalAttributes = 0;

  if (submission && surveyData) {
    backgroundCount = Object.keys(submission.demographic_info).length;
    topicKeys = Object.keys(submission.topics);
    sessionCount = topicKeys.length;

    topicKeys.forEach((key) => {
      const topic = submission.topics[key];
      totalBinaryChoice += topic.pairwise_comparisons.length;
      totalRatings += topic.candidate_ratings.length;
      totalRankings += topic.candidate_rankings.length;
      totalAttributes += topic.attribute_selections.length;
    });
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-3xl space-y-6">
        {!submitted ? (
          <SurveyCard className="p-8">
            <div className="space-y-6">
              <div className="text-center space-y-3">
                <div className="w-16 h-16 bg-primary/10 rounded-full flex items-center justify-center mx-auto">
                  <CheckCircle2Icon className="w-8 h-8 text-primary" />
                </div>
                <h1 className="text-3xl font-bold">Review Your Responses</h1>
                <p className="text-muted-foreground">
                  Please review your responses before final submission
                </p>
              </div>

              <div className="border border-border rounded-lg p-6 space-y-4">
                <h3 className="font-semibold">Response Summary</h3>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                  <div className="p-4 bg-muted/50 rounded-lg">
                    <div className="text-2xl font-bold">{backgroundCount}</div>
                    <div className="text-sm text-muted-foreground">
                      Background
                    </div>
                  </div>
                  {totalBinaryChoice > 0 && (
                    <div className="p-4 bg-muted/50 rounded-lg">
                      <div className="text-2xl font-bold">
                        {totalBinaryChoice}
                      </div>
                      <div className="text-sm text-muted-foreground">
                        Binary Choices
                      </div>
                    </div>
                  )}
                  {totalRatings > 0 && (
                    <div className="p-4 bg-muted/50 rounded-lg">
                      <div className="text-2xl font-bold">{totalRatings}</div>
                      <div className="text-sm text-muted-foreground">
                        Ratings
                      </div>
                    </div>
                  )}
                  {totalRankings > 0 && (
                    <div className="p-4 bg-muted/50 rounded-lg">
                      <div className="text-2xl font-bold">{totalRankings}</div>
                      <div className="text-sm text-muted-foreground">
                        Rankings
                      </div>
                    </div>
                  )}
                </div>

                <div className="pt-4 border-t border-border">
                  <h4 className="font-medium mb-3">Submission Details</h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-muted-foreground">
                        Browser ID:
                      </span>
                      <span className="font-mono text-xs">
                        {submission?.browser_id}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="pt-4 border-t border-border">
                  <h4 className="font-medium mb-3">Response Breakdown</h4>
                  <div className="space-y-3 text-sm">
                    {topicKeys.map((key) => {
                      const topic = submission.topics[key];
                      return (
                      <div
                        key={key}
                        className="p-3 bg-muted/30 rounded-lg"
                      >
                        <div className="font-medium mb-2">
                          {key}
                        </div>
                        <div className="grid grid-cols-2 gap-2 text-xs text-muted-foreground">
                          {topic.pairwise_comparisons.length > 0 && (
                            <div>
                              Binary: {topic.pairwise_comparisons.length}
                            </div>
                          )}
                          {topic.candidate_ratings.length > 0 && (
                            <div>Ratings: {topic.candidate_ratings.length}</div>
                          )}
                          {topic.candidate_rankings.length > 0 && (
                            <div>
                              Rankings: {topic.candidate_rankings.length}
                            </div>
                          )}
                          {topic.attribute_selections.length > 0 && (
                            <div>
                              Attributes: {topic.attribute_selections.length}
                            </div>
                          )}
                        </div>
                      </div>
                    )})}
                  </div>
                </div>
              </div>

              <div className="bg-muted/50 border border-border rounded-lg p-4">
                <p className="text-sm text-muted-foreground">
                  By submitting this survey, you confirm that your responses are
                  accurate and may be used for academic research purposes. Your
                  data will be anonymized and stored securely.
                </p>
              </div>

              <div className="flex flex-col sm:flex-row gap-3 justify-center">
                <Button variant="outline" onClick={() => navigate(-1)}>
                  <ArrowLeftIcon className="w-4 h-4 mr-2" />
                  Back
                </Button>
                <Button variant="outline" onClick={handleDownload}>
                  <DownloadIcon className="w-4 h-4 mr-2" />
                  Download JSON
                </Button>
                <Button
                  size="lg"
                  onClick={handleSubmit}
                  disabled={isSubmitting}
                  className="px-8"
                >
                  {isSubmitting ? "Submitting..." : "Submit Survey"}
                </Button>
              </div>
            </div>
          </SurveyCard>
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

              {/* Lottery Section */}
              {/* <div className="bg-primary/5 border border-primary/20 rounded-lg p-6 max-w-xl mx-auto text-left">
                {!lotterySubmitted ? (
                    <form onSubmit={handleLotterySubmit} className="space-y-4">
                        <div className="space-y-2 text-center sm:text-left">
                            <h3 className="font-semibold text-lg flex items-center justify-center sm:justify-start gap-2">
                                <span className="text-2xl">🎁</span> Win a $50 Amazon Voucher
                            </h3>
                            <p className="text-sm text-muted-foreground">
                                As a token of appreciation, you can enter our prize draw for a chance to win a <span className="font-semibold">50 USD Amazon voucher</span>. 
                                Ten winners will be selected. Please provide your email and country of residence to join the lottery.
                            </p>
                        </div>
                        
                        <div className="grid gap-4">
                            <div className="grid gap-2">
                                <Label htmlFor="email">Email</Label>
                                <Input 
                                    id="email" 
                                    type="email" 
                                    placeholder="your@email.com" 
                                    value={lotteryEmail}
                                    onChange={(e) => setLotteryEmail(e.target.value)}
                                    required
                                />
                            </div>
                            <div className="grid gap-2">
                                <Label htmlFor="country">Country of Residence</Label>
                                <Input 
                                    id="country" 
                                    type="text" 
                                    placeholder="e.g. United Kingdom" 
                                    value={lotteryCountry}
                                    onChange={(e) => setLotteryCountry(e.target.value)}
                                    required
                                />
                            </div>
                        </div>

                        <Button type="submit" className="w-full" disabled={isLotterySubmitting}>
                            {isLotterySubmitting ? "Entering..." : "Enter Lottery"}
                        </Button>
                    </form>
                ) : (
                    <div className="text-center space-y-3 py-4">
                        <div className="w-12 h-12 bg-green-500/10 rounded-full flex items-center justify-center mx-auto">
                            <CheckCircle2Icon className="w-6 h-6 text-green-600 dark:text-green-500" />
                        </div>
                        <h3 className="font-semibold text-lg">Good Luck!</h3>
                        <p className="text-muted-foreground">
                            You have been successfully entered into the gift lottery. 
                            Winners will be contacted via email.
                        </p>
                    </div>
                )}
              </div> */}

              <div className="pt-4">
                <div className="flex flex-col sm:flex-row gap-3 justify-center">
                  <Button asChild size="lg" className="px-8">
                    <a
                      // href="https://app.prolific.com/submissions/complete?cc=C1GAAVJI"
                      href="https://app.prolific.com/submissions/complete?cc=C10IMHWA"
                      target="_blank"
                      rel="noreferrer"
                    >
                      Return to Prolific and Complete Your Submission
                    </a>
                  </Button>
                  <Link to="/">
                    <Button variant="outline">Return to Home</Button>
                  </Link>
                </div>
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
