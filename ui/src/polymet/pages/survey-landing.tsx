import { useState } from "react";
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
  PlayIcon,
  Gift as GiftIcon,
} from "lucide-react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import {
  Carousel,
  CarouselContent,
  CarouselItem,
  CarouselNext,
  CarouselPrevious,
} from "@/components/ui/carousel";
import { SiteNavigation } from "@/polymet/components/site-navigation";
import heroImg from "@/assets/heroimg.png";

export function SurveyLanding() {
  const [isPlaying, setIsPlaying] = useState(false);

  return (
    <div className="min-h-screen bg-gradient-to-b from-background via-background to-muted/30">
      <SiteNavigation />

      {/* Hero Section */}
      <div className="container mx-auto px-4 py-8 md:py-12 max-w-[1400px]">
        {/* Hero with Visual - Overlapping Layout */}
        <div className="relative grid grid-cols-1 lg:grid-cols-[1fr_1.4fr] gap-0 items-center mb-20">
          <div className="space-y-4 relative z-10 lg:pr-8">
            <div className="inline-block px-4 py-2 bg-primary/10 text-primary rounded-full text-sm font-medium mb-1">
              Academic Research Study
            </div>
            <h1 className="text-4xl md:text-6xl font-bold tracking-tight leading-tight">
              Citizens' Assemblies Representation Survey
            </h1>
            <p className="text-lg md:text-xl text-muted-foreground">
              Help us understand how people think about representation in citizens’ assemblies.
            </p>
            <div className="flex flex-wrap gap-4 pt-2">
              <Link to="/welcome">
                <Button
                  size="lg"
                  className="text-base px-8 py-5 h-auto shadow-lg hover:shadow-xl transition-shadow"
                >
                  Start Survey
                  <ArrowRightIcon className="w-5 h-5 ml-2" />
                </Button>
              </Link>
            </div>
          </div>

          {/* Hero Image - Wider and Slightly Longer */}
          <div className="relative lg:absolute lg:right-0 lg:top-1/2 lg:-translate-y-1/2 lg:w-[55%] mt-8 lg:mt-0">
            <div className="relative rounded-3xl overflow-hidden shadow-2xl bg-gradient-to-br from-primary/20 via-accent/15 to-primary/10 aspect-video">
              {!isPlaying ? (
                <div 
                  className="relative w-full h-full group cursor-pointer" 
                  onClick={() => setIsPlaying(true)}
                >
                  <img
                    src={heroImg}
                    alt="Diverse group of participants of a citizens' assembly"
                    className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                  <div className="absolute inset-0 flex items-center justify-center bg-black/10 group-hover:bg-black/20 transition-colors">
                    <div className="w-20 h-20 bg-background/90 rounded-full flex items-center justify-center shadow-lg group-hover:scale-110 transition-transform">
                      <PlayIcon className="w-8 h-8 text-primary fill-primary ml-1" />
                    </div>
                  </div>
                </div>
              ) : (
                <iframe
                  src="https://www.youtube.com/embed/G3njl6vfC1k?autoplay=1"
                  title="YouTube video player"
                  className="w-full h-full"
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                  allowFullScreen
                ></iframe>
              )}
            </div>
            {/* Decorative elements */}
            <div className="absolute -top-4 -right-4 w-24 h-24 bg-primary/10 rounded-full blur-2xl"></div>
            <div className="absolute -bottom-4 -left-4 w-32 h-32 bg-primary/5 rounded-full blur-3xl"></div>
          </div>
        </div>

        {/* Prize Draw Section */}
        <div className="mb-20 flex justify-center">
          <div className="bg-gradient-to-br from-amber-50 to-yellow-50 border border-amber-200 rounded-2xl p-8 shadow-sm relative overflow-hidden w-fit">
            {/* Decorative element */}
            <div className="absolute top-0 right-0 -mt-8 -mr-8 w-32 h-32 bg-amber-100/50 rounded-full blur-3xl"></div>

            <div className="relative z-10 flex flex-col md:flex-row items-center gap-6 justify-center">
              <div className="h-16 w-16 bg-amber-100 rounded-2xl flex items-center justify-center flex-shrink-0 shadow-inner">
                <GiftIcon className="w-8 h-8 text-amber-600" />
              </div>
              <div className="text-center md:text-left">
                <h3 className="text-xl font-bold text-amber-900 mb-2">
                  Win a $50 Amazon Voucher
                </h3>
                <p className="text-lg text-amber-800/90 leading-relaxed max-w-xl">
                  Complete the survey for a chance to win a{" "}
                  <span className="font-semibold">50 USD Amazon voucher</span>.
                  Ten winners will be selected via a prize draw.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* Partner Institutes Banner */}
        <div className="mb-20">
          <div className="text-center mb-8">
            <h2 className="text-2xl md:text-3xl font-bold">
              A collaboration between
            </h2>
          </div>

          <div className="bg-card border border-border rounded-2xl p-8">
            {/* Desktop View */}
            <div className="hidden md:grid grid-cols-5 gap-8 items-center">
              {/* Empty Space */}
              <div></div>

              {/* USC Logo */}
              <div className="flex items-center justify-center p-6">
                <img
                  src="https://assets.polymet.ai/miniature-coffee-818336"
                  alt="USC - University of Southern California"
                  className="h-[108px] w-auto object-contain"
                />
              </div>

              {/* Empty Space */}
              <div></div>

              {/* Sortition Foundation Logo */}
              <div className="flex items-center justify-center p-6">
                <img
                  src="https://assets.polymet.ai/scornful-pink-998888"
                  alt="Sortition Foundation"
                  className="h-[119px] w-auto object-contain"
                />
              </div>

              {/* Empty Space */}
              <div></div>
            </div>

            {/* Mobile View */}
            <div className="md:hidden flex justify-center items-center py-4">
              <Carousel className="w-full max-w-[240px]">
                <CarouselContent>
                  <CarouselItem>
                    <div className="flex items-center justify-center p-4">
                      <img
                        src="https://assets.polymet.ai/miniature-coffee-818336"
                        alt="USC - University of Southern California"
                        className="h-[100px] w-auto object-contain"
                      />
                    </div>
                  </CarouselItem>
                  <CarouselItem>
                    <div className="flex items-center justify-center p-4">
                      <img
                        src="https://assets.polymet.ai/scornful-pink-998888"
                        alt="Sortition Foundation"
                        className="h-[110px] w-auto object-contain"
                      />
                    </div>
                  </CarouselItem>
                </CarouselContent>
                <CarouselPrevious />
                <CarouselNext />
              </Carousel>
            </div>
          </div>
        </div>

        {/* What is Citizen Assemblies Section */}
        <div className="mb-20">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-12 items-start">
            {/* Left Column - What is Citizen Assemblies */}
            <div className="bg-card border border-border rounded-2xl p-8 space-y-6">
              <div className="space-y-4">
                <div className="inline-flex items-center gap-3 mb-2">
                  <UsersIcon className="w-8 h-8 text-primary" />

                  <h2 className="text-3xl font-bold">
                    What are Citizens' Assemblies?
                  </h2>
                </div>
                <p className="text-muted-foreground leading-relaxed">
                  Citizens’ assemblies are a way for everyday people to take part directly in important public decisions.
                </p>
                <p className="text-muted-foreground leading-relaxed">
                  In a citizens’ assembly, a group of people is chosen at random from the community. They are not politicians or experts. They are people like us - shopkeepers, teachers, carers, tradespeople, doctors, students, friends, and family members - who come together to tackle a shared problem.
                </p>
                <p className="text-muted-foreground leading-relaxed">
                  The idea is simple: if decisions affect everyone, then every perspective should be represented. This means that even people who do not take part directly can still be represented by someone with a similar background and lived experiences.
                </p>
                {/* <div className="pt-4 space-y-3">
                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">Random Selection</h4>
                      <p className="text-base text-muted-foreground">
                        Participants are chosen through sortition to represent
                        the population
                      </p>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">
                        Informed Deliberation
                      </h4>
                      <p className="text-base text-muted-foreground">
                        Members learn from experts and discuss issues in depth
                      </p>
                    </div>
                  </div>
                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">
                        Policy Recommendations
                      </h4>
                      <p className="text-base text-muted-foreground">
                        Assemblies produce actionable recommendations for
                        policymakers
                      </p>
                    </div>
                  </div>
                </div> */}
              </div>
            </div>

            {/* Right Column - Survey Objective */}
            <div className="bg-card border border-border rounded-2xl p-8 space-y-6">
              <div className="space-y-4">
                <div className="inline-flex items-center gap-3 mb-2">
                  <BarChart3Icon className="w-8 h-8 text-primary" />

                  <h2 className="text-3xl font-bold">Survey Objective</h2>
                </div>
                <p className="text-muted-foreground leading-relaxed">
                  The goal of this study is to understand how people think about representation in citizens’ assemblies. In particular, we seek to gain insight into which aspects of a person’s background people find most important for feeling well represented in a citizens’ assembly.
                </p>
                <p className="text-muted-foreground leading-relaxed">
                  We will first ask a few questions about your background. You will then be asked to choose which person would better represent you and people like you, based only on the information shown about each person’s background, experiences, and situation, for two different citizens’ assemblies:
                </p>
                <ol className="list-decimal list-inside text-muted-foreground leading-relaxed space-y-1 ml-1">
                  <li>
                    The first assembly will address{" "}
                    <span className="text-[#7f1425]">various issues</span>.
                  </li>
                  <li>
                    The second assembly will focus specifically on{" "}
                    <span className="text-[#7f1425]">climate change</span>.
                  </li>
                </ol>
                <p className="text-muted-foreground leading-relaxed">
                  All responses are completely anonymous.
                </p>
              </div>
            </div>
          </div>
        </div>

        {/* FAQ Section */}
        {/* <div className="mb-20">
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
                  🎭 Is my identity protected?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Absolutely! Your participation is 100% anonymous. We don't
                  collect any personally identifiable information such as names,
                  email addresses, IP addresses, or location data. Your
                  responses cannot be traced back to you in any way.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-2"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  💾 Where does my data go?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Your responses are saved locally in your browser as you work
                  through the survey. When you submit, your data is securely
                  transmitted to our research database using encrypted
                  connections (HTTPS/TLS). All data is stored on secure servers
                  with strict access controls.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-3"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  🔬 What happens with my responses?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Your data will be used exclusively for academic research on
                  representation in citizens' assemblies. Results will be
                  published in aggregate form only—no individual responses will
                  ever be identifiable. The anonymized data may be shared with
                  other researchers to advance democratic innovation.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-4"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  🛡️ How secure is my information?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  We use industry-standard encryption (HTTPS/TLS) for all data
                  transmission. Our servers are protected by firewalls and
                  multi-layer access controls. Only authorized research team
                  members can access the data, and all access is logged and
                  monitored for security.
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-5"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  🚪 Can I change my mind later?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  You can stop participating at any time before completing the
                  survey, and your partial responses won't be submitted.
                  However, since responses are completely anonymous, we cannot
                  identify and remove individual submissions after they've been
                  submitted. This anonymity protects your privacy!
                </AccordionContent>
              </AccordionItem>

              <AccordionItem
                value="item-6"
                className="bg-card border border-border rounded-xl px-6 data-[state=open]:shadow-lg transition-shadow"
              >
                <AccordionTrigger className="text-xl font-semibold hover:no-underline py-6">
                  ✅ Is this research ethically approved?
                </AccordionTrigger>
                <AccordionContent className="text-base text-muted-foreground leading-relaxed pb-6">
                  Yes! This research has been thoroughly reviewed and approved
                  by our institutional review board (IRB). The study follows all
                  ethical guidelines for human subjects research, including
                  informed consent, data protection, and participant rights.
                  Your wellbeing and privacy are our top priorities.
                </AccordionContent>
              </AccordionItem>
            </Accordion>
          </div>
        </div> */}

        {/* Question Types */}
        {/* <div className="mb-20">
          <div className="text-center mb-12">
            <div className="inline-flex items-center gap-3 mb-4">
              <ClipboardListIcon className="w-8 h-8 text-primary" />

              <h2 className="text-3xl md:text-4xl font-bold">Question Types</h2>
            </div>
            <p className="text-muted-foreground text-lg max-w-3xl mx-auto">
              The survey uses multiple assessment methods to understand your
              representation preferences
            </p>
          </div> */}
          {/* Assessment Methods */}
          {/* <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
            
            <div className="bg-card border border-border rounded-2xl p-8 space-y-6">
              <div className="space-y-4">
                <h3 className="text-2xl font-semibold text-primary">
                  Representation Assessment
                </h3>
                <p className="text-muted-foreground">
                  Evaluate potential citizens' assembly participants using three
                  different methods:
                </p>

                <div className="space-y-3 mt-6">
                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">
                        Pairwise Comparison
                      </h4>
                      <p className="text-base text-muted-foreground">
                        Choose between two candidates based on who would better
                        represent you
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">Rating Scale</h4>
                      <p className="text-base text-muted-foreground">
                        Rate how well each candidate would represent you on a
                        5-point scale
                      </p>
                    </div>
                  </div>

                  <div className="flex items-start gap-3">
                    <CheckCircle2Icon className="w-5 h-5 text-primary mt-1 flex-shrink-0" />

                    <div>
                      <h4 className="font-semibold mb-1">Ranking</h4>
                      <p className="text-base text-muted-foreground">
                        Rank multiple candidates from best to least
                        representative
                      </p>
                    </div>
                  </div>
                </div>
              </div> */}

              {/* Figure: Question Types */}
              {/* <div className="mt-6 rounded-xl overflow-hidden border border-border">
                <img
                  src="https://assets.polymet.ai/charming-plum-424707"
                  alt="Visual examples of assessment methods: Pairwise Comparison, Rating Scale, and Ranking"
                  className="w-full h-auto object-contain"
                />
              </div>
            </div> */}

            {/* Demographics & Topics */}
            {/* <div className="space-y-8">
              <div className="bg-card border border-border rounded-2xl p-8 space-y-4">
                <h3 className="text-2xl font-semibold text-primary">
                  Demographic Questions
                </h3>
                <p className="text-muted-foreground">
                  Answer background questions about your own demographic
                  attributes, including:
                </p>
                <div className="grid grid-cols-2 gap-3 mt-4">
                  <div className="flex items-center gap-2 text-base">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Age group</span>
                  </div>
                  <div className="flex items-center gap-2 text-base">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Gender</span>
                  </div>
                  <div className="flex items-center gap-2 text-base">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Education level</span>
                  </div>
                  <div className="flex items-center gap-2 text-base">
                    <div className="w-2 h-2 rounded-full bg-primary"></div>
                    <span>Living area</span>
                  </div>
                  <div className="flex items-center gap-2 text-base">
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
                    <p className="text-base text-muted-foreground">
                      Diverse topics over time
                    </p>
                  </div>
                  <div className="p-4 bg-primary/5 rounded-lg border border-primary/20">
                    <h4 className="font-semibold mb-1">
                      Climate Policy Assembly
                    </h4>
                    <p className="text-base text-muted-foreground">
                      Focused on environmental policy
                    </p>
                  </div>
                </div>
              </div> 
            </div>
          </div> 
        </div> */}

        {/* Survey Info */}
        <div className="bg-gradient-to-br from-primary/10 via-primary/5 to-transparent border-2 border-primary/20 rounded-3xl p-10 mb-16">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-8 mb-8">
            <div className="text-center">
              <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-primary/10 flex items-center justify-center">
                <span className="text-3xl">⏱️</span>
              </div>
              <div className="text-4xl font-bold text-primary mb-2">10 min</div>
              <div className="text-sm font-medium text-muted-foreground">
                Estimated Time
              </div>
            </div>
            <div className="text-center">
              <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-primary/10 flex items-center justify-center">
                <span className="text-3xl">📋</span>
              </div>
              <div className="text-4xl font-bold text-primary mb-2">22</div>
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

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-base">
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
          {/*<p className="text-muted-foreground mb-8 max-w-2xl mx-auto">
            Your participation helps advance our understanding of democratic
            representation in citizens' assemblies
          </p>*/}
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
