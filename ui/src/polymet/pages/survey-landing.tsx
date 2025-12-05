import { Button } from "@/components/ui/button";
import { Link } from "react-router-dom";
import {
  BarChart3Icon,
  UsersIcon,
  ClipboardListIcon,
  ArrowRightIcon,
  CheckCircle2Icon,
  DownloadIcon,
  HelpCircleIcon,
} from "lucide-react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import heroImage from "@/assets/hero.png";
import questionsImage from "@/assets/questions.png";

export function SurveyLanding() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-background via-background to-muted/30">
      {/* Hero Section */}
      <div className="container mx-auto px-4 py-12 md:py-20 max-w-7xl">
        {/* Hero with Visual */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-center mb-20">
          <div className="space-y-6">
            <div className="inline-block px-4 py-2 bg-primary/10 text-primary rounded-full text-sm font-medium mb-2">
              Academic Research Study
            </div>
            <h1 className="text-4xl md:text-6xl font-bold tracking-tight leading-tight">
              Citizen Assembly Representation Survey
            </h1>
            <p className="text-lg md:text-xl text-muted-foreground">
              Help us understand how demographic attributes influence
              representation preferences in citizen assemblies
            </p>
            <div className="flex flex-wrap gap-4 pt-4">
              <Link to="/welcome">
                <Button
                  size="lg"
                  className="text-lg px-8 py-6 h-auto shadow-lg hover:shadow-xl transition-shadow"
                >
                  Start Survey
                  <ArrowRightIcon className="w-5 h-5 ml-2" />
                </Button>
              </Link>
              <Link to="/statistics">
                <Button
                  size="lg"
                  variant="outline"
                  className="text-lg px-8 py-6 h-auto"
                >
                  View Statistics
                  <BarChart3Icon className="w-5 h-5 ml-2" />
                </Button>
              </Link>
              <Link to="/data-download">
                <Button
                  size="lg"
                  variant="outline"
                  className="text-lg px-8 py-6 h-auto"
                >
                  Download Data
                  <DownloadIcon className="w-5 h-5 ml-2" />
                </Button>
              </Link>
            </div>
          </div>

          {/* Hero Illustration Placeholder */}
          <div className="relative">
            <img
              src={heroImage}
              alt="Citizen Assembly Representation"
              className="w-full h-auto rounded-3xl shadow-2xl relative z-10"
            />
            {/* Decorative elements */}
            <div className="absolute -top-4 -right-4 w-24 h-24 bg-primary/10 rounded-full blur-2xl"></div>
            <div className="absolute -bottom-4 -left-4 w-32 h-32 bg-primary/5 rounded-full blur-3xl"></div>
          </div>
        </div>

        {/* FAQ Section */}
        <div className="mb-20">
          <div className="text-center mb-12">
            <div className="inline-flex items-center gap-3 mb-4">
              <HelpCircleIcon className="w-8 h-8 text-primary" />

              <h2 className="text-3xl md:text-4xl font-bold">
                Frequently Asked Questions
              </h2>
            </div>
            <p className="text-muted-foreground text-lg max-w-3xl mx-auto">
              Your privacy and data security are our top priorities
            </p>
          </div>

          <div className="max-w-7xl mx-auto">
            <Accordion type="single" collapsible className="space-y-4">
              <AccordionItem
                value="item-1"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  Is my participation anonymous?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Yes, your participation is completely anonymous. We do not
                  collect any personally identifiable information such as names,
                  email addresses, IP addresses, or location data. Your
                  responses cannot be traced back to you.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-2"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  How is my data stored?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Your responses are stored locally in your browser while you
                  complete the survey. Upon submission, the data is securely
                  transmitted to our research database using encrypted
                  connections. All data is stored on secure servers with
                  restricted access.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-3"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  How will my data be used?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Your data will be used exclusively for academic research on
                  representation in citizen assemblies. Results will be
                  published in aggregate form only, with no individual responses
                  identifiable. The data may be shared with other researchers in
                  anonymized form.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-4"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  What security measures are in place?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  We use industry-standard encryption (HTTPS/TLS) for all data
                  transmission. Our servers are protected by firewalls and
                  access controls. Only authorized research team members can
                  access the data, and all access is logged and monitored.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-5"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  Can I withdraw my data?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Since responses are anonymous, we cannot identify and remove
                  individual submissions after they are submitted. However, you
                  can stop participating at any time before completing the
                  survey, and your partial responses will not be submitted.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-6"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  Is this research ethically approved?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Yes, this research has been reviewed and approved by our
                  institutional review board (IRB). The study follows all
                  ethical guidelines for human subjects research, including
                  informed consent, data protection, and participant rights.
                </AccordionContent>
              </AccordionItem>
            </Accordion>
          </div>
        </div>

        {/* Question Types */}
        <div className="mb-20">
          <div className="text-center mb-12">
            <div className="inline-flex items-center gap-3 mb-4">
              <ClipboardListIcon className="w-8 h-8 text-primary" />

              <h2 className="text-3xl md:text-4xl font-bold">Question Types</h2>
            </div>
            <p className="text-muted-foreground text-lg max-w-3xl mx-auto">
              The survey uses multiple assessment methods to understand your
              representation preferences
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
            {/* Assessment Methods */}
            <div className="bg-card border border-border rounded-2xl p-8 space-y-6">
              <div className="space-y-4">
                <h3 className="text-2xl font-semibold text-primary">
                  Representation Assessment
                </h3>
                <p className="text-muted-foreground">
                  Evaluate potential citizen assembly participants using three
                  different methods:
                </p>

                <div className="space-y-3 mt-6">
                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">
                        Pairwise Comparison
                      </h4>
                      <p className="text-sm text-muted-foreground">
                        Choose between two candidates based on who would better
                        represent you
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">Rating Scale</h4>
                      <p className="text-sm text-muted-foreground">
                        Rate how well each candidate would represent you on a
                        5-point scale
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">Ranking</h4>
                      <p className="text-sm text-muted-foreground">
                        Rank multiple candidates from best to least
                        representative
                      </p>
                    </div>
                  </div>
                </div>
              </div>

              {/* Figure Placeholder */}
              <div className="mt-6">
                <img
                  src={questionsImage}
                  alt="Question Types"
                  className="w-full h-auto rounded-xl shadow-md border border-border"
                />
              </div>
            </div>

            {/* Demographics & Topics */}
            <div className="space-y-8">
              <div className="bg-card border border-border rounded-2xl p-8 space-y-4">
                <h3 className="text-2xl font-semibold text-primary">
                  Demographic Questions
                </h3>
                <p className="text-muted-foreground">
                  Answer background questions about your own demographic
                  attributes, including:
                </p>
                <div className="grid grid-cols-2 gap-3 mt-4">
                  <div className="flex items-center gap-2 text-sm">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Age group</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Gender</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Education level</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Living area</span>
                  </div>
                  <div className="flex items-center gap-2 text-sm">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>And more...</span>
                  </div>
                </div>
              </div>

              <div className="bg-card border border-border rounded-2xl p-8 space-y-4">
                <h3 className="text-2xl font-semibold text-primary">
                  Two Assembly Topics
                </h3>
                <p className="text-muted-foreground">
                  Compare representation preferences across different scenarios:
                </p>
                <div className="space-y-3 mt-4">
                  <div className="p-4 bg-primary/5 rounded-lg border border-primary/20">
                    <h4 className="font-semibold mb-1">General Assembly</h4>
                    <p className="text-sm text-muted-foreground">
                      Diverse topics over time
                    </p>
                  </div>
                  <div className="p-4 bg-primary/5 rounded-lg border border-primary/20">
                    <h4 className="font-semibold mb-1">
                      Climate Policy Assembly
                    </h4>
                    <p className="text-sm text-muted-foreground">
                      Focused on environmental policy
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Survey Info */}
        <div className="bg-gradient-to-br from-primary/10 via-primary/5 to-transparent border-2 border-primary/20 rounded-3xl p-10 mb-16">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mb-8">
            <div className="text-center">
              <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-primary/10 flex items-center justify-center">
                <span className="text-3xl">⏱️</span>
              </div>
              <div className="text-4xl font-bold text-primary mb-2">30 min</div>
              <div className="text-sm font-medium text-muted-foreground">
                Estimated Time
              </div>
            </div>
            <div className="text-center">
              <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-primary/10 flex items-center justify-center">
                <span className="text-3xl">📋</span>
              </div>
              <div className="text-4xl font-bold text-primary mb-2">42</div>
              <div className="text-sm font-medium text-muted-foreground">
                Total Questions
              </div>
            </div>
            <div className="text-center">
              <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-primary/10 flex items-center justify-center">
                <span className="text-3xl">🔒</span>
              </div>
              <div className="text-4xl font-bold text-primary mb-2">100%</div>
              <div className="text-sm font-medium text-muted-foreground">
                Anonymous
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
            <div className="flex items-start gap-3 p-4 bg-background/50 rounded-xl">
              <CheckCircle2Icon className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />

              <p>Responses saved automatically as you progress</p>
            </div>
            <div className="flex items-start gap-3 p-4 bg-background/50 rounded-xl">
              <CheckCircle2Icon className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />

              <p>Data stored locally and used only for research</p>
            </div>
            <div className="flex items-start gap-3 p-4 bg-background/50 rounded-xl">
              <CheckCircle2Icon className="w-5 h-5 text-primary flex-shrink-0 mt-0.5" />

              <p>Part of academic research on representation</p>
            </div>
          </div>
        </div>

        {/* CTA */}
        <div className="text-center bg-card border border-border rounded-3xl p-12">
          <h3 className="text-2xl font-bold mb-4">Ready to Begin?</h3>
          <p className="text-muted-foreground mb-8 max-w-2xl mx-auto">
            Your participation helps advance our understanding of democratic
            representation in citizen assemblies
          </p>
          <Link to="/welcome">
            <Button
              size="lg"
              className="text-lg px-12 py-7 h-auto shadow-lg hover:shadow-xl transition-all"
            >
              Start Survey
              <ArrowRightIcon className="w-5 h-5 ml-2" />
            </Button>
          </Link>
          <p className="text-sm text-muted-foreground mt-6">
            By starting the survey, you consent to participate in this research
            study
          </p>
        </div>
      </div>
    </div>
  );
}
