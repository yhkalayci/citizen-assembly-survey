import { Button } from "@/components/ui/button";
import { SurveyCard } from "@/polymet/components/survey-card";
import { ClockIcon, FileTextIcon, UsersIcon } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useSurvey } from "@/context/survey-context";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";

export function SurveyWelcome() {
  const { startSurvey, isLoading, error } = useSurvey();
  const navigate = useNavigate();

  // Static metadata for welcome page (could also be fetched if needed)
  const title = "Citizens' Assemblies Representation Survey";
  const estimatedTime = "10 minutes";
  const totalQuestions = "23"; // or fetch count
  // const description = "This survey examines how citizens prefer to be represented in citizen assembly panels based on demographic characteristics.";
  // const description = "This survey examines how citizens prefer to be represented in citizens’ assembly panels based on demographic characteristics. All responses are anonymous and will not be published or used for research; they are intended solely to guide the initial stages of a research project and to inform the design of future ethics modules and course materials.";
  const description = "The goal of this study is to understand how people think about representation in citizens’ assemblies. In particular, we seek to gain insight into which aspects of a person’s background—such as age, gender, or other demographic characteristics—people find most important for feeling well represented in a citizens’ assembly.</br>To do this, we will first ask a few questions about your background. You will then see 16 questions where you will be asked to choose which person would better represent you and people like you, based only on the information shown about each person’s background, experiences, and situation.</br>All responses are completely anonymous."

  const handleStartSurvey = async () => {
    await startSurvey();
    navigate("/background/1");
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-3xl space-y-6">
        <div className="text-center space-y-3">
          <div className="flex items-center justify-center gap-2">
            <h1 className="text-4xl font-bold tracking-tight">{title}</h1>
            <TextToSpeechButton text={`${title}. ${description.replace(/<\/?[^>]+(>|$)/g, "")}`} />
          </div>
          <p 
            className="text-lg text-muted-foreground max-w-2xl mx-auto text-left"
            dangerouslySetInnerHTML={{ __html: description }}
          />
        </div>

        <SurveyCard className="p-8">
          <div className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="flex items-start gap-3">
                <div className="p-2 bg-primary/10 rounded-lg">
                  <ClockIcon className="w-5 h-5 text-primary" />
                </div>
                <div>
                  <div className="font-semibold">Estimated Time</div>
                  <div className="text-sm text-muted-foreground">
                    {estimatedTime}
                  </div>
                </div>
              </div>

              <div className="flex items-start gap-3">
                <div className="p-2 bg-primary/10 rounded-lg">
                  <FileTextIcon className="w-5 h-5 text-primary" />
                </div>
                <div>
                  <div className="font-semibold">Total Questions</div>
                  <div className="text-sm text-muted-foreground">
                    {totalQuestions} questions
                  </div>
                </div>
              </div>

              {/* <div className="flex items-start gap-3">
                <div className="p-2 bg-primary/10 rounded-lg">
                  <UsersIcon className="w-5 h-5 text-primary" />
                </div>
                <div>
                  <div className="font-semibold">Purpose</div>
                  <div className="text-sm text-muted-foreground">
                    Academic Research
                  </div>
                </div>
              </div> */}
            </div>

            <div className="border-t border-border pt-6">
              <h3 className="font-semibold mb-3">What to Expect</h3>
              <ul className="space-y-2 text-sm text-muted-foreground">
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">•</span>
                  <span>
                    Answer background questions about your demographics
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">•</span>
                  <span>
                    Rank potential representatives for two different citizens'
                    assemblies scenarios
                  </span>
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">•</span>
                  <span>
                    Your responses will be saved automatically as you progress
                  </span>
                </li>
                {/* <li className="flex items-start gap-2">
                  <span className="text-primary mt-1">•</span>
                  <span>
                    All data is stored locally and used only for research
                    purposes
                  </span>
                </li> */}
              </ul>
            </div>

            <div className="bg-primary/5 rounded-lg p-4 text-sm text-muted-foreground flex gap-3 items-start mt-6">
              <span className="text-xl shrink-0">🎁</span>
              <p>
                Complete the survey for a chance to win a $50 Amazon voucher. Ten winners will be selected via a prize draw.
              </p>
            </div>

            <div className="flex justify-center pt-4">
              <Button size="lg" className="px-8" onClick={handleStartSurvey} disabled={isLoading}>
                {isLoading ? "Starting..." : "Start Survey"}
              </Button>
            </div>
            {error && <p className="text-red-500 text-center mt-2">{error}</p>}
          </div>
        </SurveyCard>

        <p className="text-center text-sm text-muted-foreground">
          This survey is part of academic research on citizens' assemblies
          representation
        </p>
      </div>
    </div>
  );
}
