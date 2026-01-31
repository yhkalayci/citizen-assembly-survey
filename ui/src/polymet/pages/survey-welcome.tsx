import { useState } from "react";
import { Button } from "@/components/ui/button";
import { SurveyCard } from "@/polymet/components/survey-card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { ClockIcon, FileTextIcon, UsersIcon } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { useSurvey } from "@/context/survey-context";
import { TextToSpeechButton } from "@/components/ui/text-to-speech-button";

export function SurveyWelcome() {
  const { startSurvey, isLoading, error } = useSurvey();
  const [isTermsAccepted, setIsTermsAccepted] = useState(false);
  const navigate = useNavigate();

  // Static metadata for welcome page (could also be fetched if needed)
  const title = "Citizens' Assemblies Representation Survey";
  const estimatedTime = "10 minutes";
  const totalQuestions = "24"; // or fetch count
  const descriptionText = "The goal of this study is to understand how people think about representation in citizens’ assemblies. In particular, we seek to gain insight into which aspects of a person’s background people find most important for feeling well represented in a citizens’ assembly. We will first ask a few questions about your background. You will then be asked questions about which person you feel would better represent you, as someone who shares a similar background, experiences, and concerns, for two different citizens’ assemblies: The first assembly will address various issues. The second assembly will focus specifically on climate change. All responses are completely anonymous.";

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
            <TextToSpeechButton text={`${title}. ${descriptionText}`} />
          </div>
          <div className="text-lg text-muted-foreground max-w-2xl mx-auto text-left space-y-4">
            <p>
              The goal of this study is to understand how people think about representation in citizens’ assemblies. In particular, we seek to gain insight into which aspects of a person’s background people find most important for feeling well represented in a citizens’ assembly.
            </p>
            <p>
              We will first ask a few questions about your background. You will then be asked questions about which person you feel would better represent you, as someone who shares a similar background, experiences, and concerns, for two different citizens’ assemblies:
            </p>
            <ol className="list-decimal ml-6 space-y-2">
              <li>
                The first assembly will address{" "}
                <span className="text-[#7f1425]">various issues</span>.
              </li>
              <li>
                The second assembly will focus specifically on{" "}
                <span className="text-[#7f1425]">climate change</span>.
              </li>
            </ol>
            <p>
              All responses are completely anonymous.
            </p>
          </div>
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

            {/* <div className="border-t border-border pt-6">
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
              </ul>
            </div> */}

            {/* <div className="bg-primary/5 rounded-lg p-4 text-sm text-muted-foreground flex gap-3 items-start mt-6">
              <span className="text-xl shrink-0">🎁</span>
              <p>
                Complete the survey for a chance to win a 50 USD Amazon voucher. Ten winners will be selected via a prize draw.
              </p>
            </div> */}

            <div className="flex items-center space-x-2 justify-center pt-6">
  <Checkbox
    id="terms"
    checked={isTermsAccepted}
    onCheckedChange={(checked) => setIsTermsAccepted(checked as boolean)}
  />
  <label
    htmlFor="terms"
    className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
  >
    Before starting the survey, please accept the{" "}
    <Dialog>
      <DialogTrigger asChild>
        <span className="underline cursor-pointer text-primary hover:text-primary/80">
          terms and conditions
        </span>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Terms and Conditions</DialogTitle>
          <DialogDescription className="pt-4 text-left space-y-4">
            <p>
              If you decide to participate in this study, you will be asked to
              complete an online survey for approximately 10 minutes.
            </p>
            <p>
              The results may be included in a research publication. Participants
              will not be identified in the results. We will take reasonable
              measures to protect the security of all your personal information.
              All data will be de-identified prior to any publication or
              presentations. We may share your data, de-identified with other
              researchers in the future.
            </p>

            {/* --- "Read more" Button Added Here --- */}
            <div className="pt-2">
              <a
                href="../public/Information-Sheet-7.23.24-2.pdf" //
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center justify-center rounded-md text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none ring-offset-background bg-primary text-primary-foreground hover:bg-primary/90 h-10 px-4 py-2"
              >
                Read more
              </a>
            </div>
            
          </DialogDescription>
        </DialogHeader>
      </DialogContent>
    </Dialog>
  </label>
</div>

            <div className="flex justify-center pt-4">
              <Button
                size="lg"
                className="px-8"
                onClick={handleStartSurvey}
                disabled={isLoading || !isTermsAccepted}
              >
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
