import { useParams, Link } from "react-router-dom";
import { SurveyCard } from "@/polymet/components/survey-card";
import { SurveyProgress } from "@/polymet/components/survey-progress";
import { Button } from "@/components/ui/button";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";
import { useSurvey } from "@/context/survey-context";
import { getVisibleDemographicQuestions, getTotalQuestionsCount, getTopicQuestionsCount } from "@/lib/survey-utils";
import { stripHtml } from "@/lib/utils";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";

export function SurveyInstruction() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const { surveyData, isLoading } = useSurvey();
  const currentSessionId = parseInt(sessionId || "1");
  const sessionIndex = currentSessionId - 1;
  console.log(sessionId);
  console.log(currentSessionId);
  console.log(sessionIndex);

  // Determine loading/error state
  const isDataMissing = !surveyData || !surveyData.topics;
  const showLoading = isLoading || isDataMissing;

  // Helper to get user country from local storage
  const userCountry = (() => {
    if (typeof window === 'undefined') return "UK";
    const saved = localStorage.getItem(ANSWERS_KEY);
    if (!saved) return "UK";
    const parsed = JSON.parse(saved);
    const demographic_info = parsed.demographic_info || {};
    
    if (!surveyData || !surveyData["demographic info"]) return "UK";
    const allBackgroundQuestions = surveyData["demographic info"];
    const countryQuestion = allBackgroundQuestions.find(q => 
      q.question.toLowerCase().includes("country") || 
      q.question.toLowerCase().includes("residence")
    );
    if (!countryQuestion) return "UK";
    return demographic_info[countryQuestion.id] || "UK";
  })();

  // Safe access to data
  const topic = !showLoading && surveyData && surveyData.topics ? surveyData.topics[sessionIndex] : null;
  
  const backgroundCount = !showLoading && surveyData ? 
    getVisibleDemographicQuestions(surveyData["demographic info"] || [], userCountry).length 
    : 0;
  
  // Calculate previous questions count
  const previousSessionsQuestions = !showLoading && surveyData ? 
    surveyData.topics.slice(0, sessionIndex).reduce((acc, t) => acc + getTopicQuestionsCount(t), 0)
    : 0;

  const currentStep = backgroundCount + previousSessionsQuestions;
  const totalSteps = getTotalQuestionsCount(surveyData, userCountry);

  const nextRoute = `/binary-choice/${currentSessionId}/0`;

  const getPreviousRoute = () => {
    if (currentSessionId === 1) {
      return `/background/${backgroundCount}`;
    } else {
      if (!surveyData) return "/";
      const prevSessionId = currentSessionId - 1;
      const prevTopic = surveyData.topics[prevSessionId - 1];
      
      if (!prevTopic) return "/";

      // Check if previous topic has attribute selection
      if (prevTopic.attribute_selection_questions && prevTopic.attribute_selection_questions.length > 0) {
          return `/attribute-selection/${prevSessionId}`;
      }
      
      // Else go to ranking (last ranking question)
      if (prevTopic.ranking_questions && prevTopic.ranking_questions.length > 0) {
          return `/ranking/${prevSessionId}/${prevTopic.ranking_questions.length - 1}`;
      }
      
      // Else go to rating (last rating)
      if (prevTopic.rating_questions && prevTopic.rating_questions.length > 0) {
          return `/rating/${prevSessionId}/${prevTopic.rating_questions.length - 1}`;
      }

      // Else go to binary choice (last)
      if (prevTopic.pairwise_questions && prevTopic.pairwise_questions.length > 0) {
          return `/binary-choice/${prevSessionId}/${prevTopic.pairwise_questions.length - 1}`;
      }
      
      return `/instruction/${prevSessionId}`;
    }
  };
  
  // Helper function to color specific words in the title
  const renderTopicTitle = (title: string) => {
    const highlights = ["Climate Change", "Climate"];
    const regex = new RegExp(`(${highlights.join('|')})`, 'gi');
    
    return title.split(regex).map((part, index) => {
      const isHighlight = highlights.some(h => h.toLowerCase() === part.toLowerCase());
      return isHighlight ? (
        <span key={index} className="text-[#7f1425]">{part}</span>
      ) : (
        <span key={index}>{part}</span>
      );
    });
  };

  if (showLoading) {
    return <div className="min-h-screen flex items-center justify-center">Loading...</div>;
  }

  // NOTE: Even though we have an early return above, there are no hooks declared after it.
  // However, to be absolutely safe against "Rendered fewer hooks" errors if any invisible hooks exist,
  // we could nest everything. But simpler verification shows no hooks after this.
  // The user reported crash #300. If this persists, something else is wrong.
  // Let's try to KEEP the early return for Loading as it's cleaner, but ensure NO access to 'topic' before it.
  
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

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-4xl space-y-6">
        <SurveyProgress currentStep={currentStep} totalSteps={totalSteps} />

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-4">
                <h1 className="text-3xl font-bold">{renderTopicTitle(topic.short_name)}</h1>
                <TextToSpeechButton text={stripHtml(topic.description || "")} />
              </div>
              <div className="h-1 w-20 bg-primary rounded-full" />
            </div>

            <div 
              className="prose prose-sm max-w-none text-muted-foreground leading-relaxed [&_p]:mb-4"
              dangerouslySetInnerHTML={{ __html: topic.description || "" }}
            />

            {/* <div className="bg-muted/50 border border-border rounded-lg p-4">
              <h3 className="font-semibold mb-2">What to Expect</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                {[
                  {
                    count: topic.pairwise_questions?.length || 0,
                    text: "Choose between two candidates",
                  },
                  {
                    count: topic.rating_questions?.length || 0,
                    text: "Rate individual candidates on a 5-point scale",
                  },
                  {
                    count: topic.ranking_questions?.length || 0,
                    text: "Rank 5 candidates by dragging and dropping",
                  },
                  {
                    count: topic.attribute_selection_questions?.length || 0,
                    text: "Select the 5 most important demographic attributes",
                  },
                ]
                  .filter((item) => item.count > 0)
                  .map((item, index) => (
                    <li key={index} className="flex items-start gap-2">
                      <span className="text-primary mt-1">{index + 1}.</span>
                      <span>
                        {item.text} ({item.count} question
                        {item.count !== 1 ? "s" : ""})
                      </span>
                    </li>
                  ))}
              </ul>
            </div> */}

            <div className="flex justify-between pt-4">
              <Link to={getPreviousRoute()}>
                <Button variant="outline" size="lg" className="px-8">
                  Back
                </Button>
              </Link>
              <Link to={nextRoute}>
                <Button size="lg" className="px-8">
                  Continue to Questions
                </Button>
              </Link>
            </div>
          </div>
        </SurveyCard>
      </div>
    </div>
  );
}
