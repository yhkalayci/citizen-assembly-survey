export interface SurveyMetadata {
  title: string;
  estimatedTime: string;
  totalQuestions: number;
  description: string;
}

export interface BackgroundQuestion {
  id: number;
  type: "background";
  question: string;
  options: string[];
}

export interface Candidate {
  id: string;
  name: string;
  "Age Group": string;
  Gender: string;
  "Living Area": string;
  "Education Level": string;
}

export interface RankingQuestion {
  id: string;
  question: string;
  instructions: string;
  attributes: string[];
  candidates: Candidate[];
}

export interface InstructionPage {
  title: string;
  fullDescription: string;
  continueButton: string;
}

export interface BinaryChoiceQuestion {
  id: string;
  question: string;
  candidateA: Candidate;
  candidateB: Candidate;
  attributes: string[];
}

export interface RatingQuestion {
  id: string;
  question: string;
  candidate: Candidate;
  attributes: string[];
  scale: string[];
}

export interface AttributeSelectionQuestion {
  id: string;
  question: string;
  instructions: string;
  attributes: string[];
  maxSelection: number;
}

export interface RankingSession {
  id: number;
  type: "rankingSession";
  sessionId: number;
  sessionTitle: string;
  instructionPage: InstructionPage;
  summary: string;
  binaryChoiceQuestions: BinaryChoiceQuestion[];
  ratingQuestions: RatingQuestion[];
  rankingQuestions: RankingQuestion[];
  attributeSelection: AttributeSelectionQuestion;
}

export type Question = BackgroundQuestion | RankingSession;

export interface SurveyData {
  surveyMetadata: SurveyMetadata;
  questions: Question[];
}

export const surveyData: SurveyData = {
  surveyMetadata: {
    title: "Citizen Assembly Representation Survey",
    estimatedTime: "30 minutes",
    totalQuestions: 42,
    description:
      "This survey examines how citizens prefer to be represented in citizen assembly panels based on demographic characteristics.",
  },
  questions: [
    {
      id: 1,
      type: "background",
      question: "What is your age group?",
      options: ["18-29", "30-44", "45-59", "60-74", "75+"],
    },
    {
      id: 2,
      type: "background",
      question: "What is your gender?",
      options: ["Male", "Female", "Non-binary", "Prefer not to say", "Other"],
    },
    {
      id: 3,
      type: "background",
      question: "What type of area do you live in?",
      options: [
        "Urban (Large city)",
        "Suburban",
        "Small town",
        "Rural",
        "Remote rural",
      ],
    },
    {
      id: 4,
      type: "background",
      question: "What is your highest level of education?",
      options: [
        "High school or less",
        "Some college",
        "Bachelor's degree",
        "Postgraduate degree",
      ],
    },
    {
      id: 5,
      type: "rankingSession",
      sessionId: 1,
      sessionTitle: "Climate Change Citizen Assembly",
      instructionPage: {
        title: "Scenario 1: Climate Change Citizen Assembly",
        fullDescription:
          "Imagine your community is establishing a recurring citizen assembly that will meet regularly to discuss and make recommendations on climate change issues. This assembly will address climate change policy, from infrastructure and education to healthcare and economic development. The assembly aims to represent the full diversity of the community.\n\nYou have been selected but cannot participate. Instead, you can help choose who should represent your perspective. You will answer several questions about potential representatives with different demographic backgrounds.",
        continueButton: "Continue to Questions",
      },
      summary: "Climate Change Citizen Assembly - climate change policy",
      binaryChoiceQuestions: [
        {
          id: "5-bc-1",
          question:
            "Which of these two individuals do you think would better represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc1-a",
            name: "Participant A",
            "Age Group": "18-29",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Bachelor's degree",
          },
          candidateB: {
            id: "bc1-b",
            name: "Participant B",
            "Age Group": "60-74",
            Gender: "Male",
            "Living Area": "Rural",
            "Education Level": "High school or less",
          },
        },
        {
          id: "5-bc-2",
          question:
            "Which of these two individuals do you think would better represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc2-a",
            name: "Participant C",
            "Age Group": "30-44",
            Gender: "Non-binary",
            "Living Area": "Suburban",
            "Education Level": "Master's degree",
          },
          candidateB: {
            id: "bc2-b",
            name: "Participant D",
            "Age Group": "45-59",
            Gender: "Female",
            "Living Area": "Small town",
            "Education Level": "Some college",
          },
        },
        {
          id: "5-bc-3",
          question:
            "Which of these two individuals do you think would better represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc3-a",
            name: "Participant E",
            "Age Group": "75+",
            Gender: "Male",
            "Living Area": "Remote rural",
            "Education Level": "Doctoral degree",
          },
          candidateB: {
            id: "bc3-b",
            name: "Participant F",
            "Age Group": "18-29",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Some college",
          },
        },
        {
          id: "5-bc-4",
          question:
            "Which of these two individuals do you think would better represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc4-a",
            name: "Participant G",
            "Age Group": "30-44",
            Gender: "Male",
            "Living Area": "Urban",
            "Education Level": "Bachelor's degree",
          },
          candidateB: {
            id: "bc4-b",
            name: "Participant H",
            "Age Group": "45-59",
            Gender: "Female",
            "Living Area": "Suburban",
            "Education Level": "Master's degree",
          },
        },
        {
          id: "5-bc-5",
          question:
            "Which of these two individuals do you think would better represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc5-a",
            name: "Participant I",
            "Age Group": "60-74",
            Gender: "Non-binary",
            "Living Area": "Small town",
            "Education Level": "High school or less",
          },
          candidateB: {
            id: "bc5-b",
            name: "Participant J",
            "Age Group": "30-44",
            Gender: "Female",
            "Living Area": "Rural",
            "Education Level": "Doctoral degree",
          },
        },
        {
          id: "5-bc-6",
          question:
            "Which of these two individuals do you think would better represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc6-a",
            name: "Participant K",
            "Age Group": "18-29",
            Gender: "Male",
            "Living Area": "Suburban",
            "Education Level": "Bachelor's degree",
          },
          candidateB: {
            id: "bc6-b",
            name: "Participant L",
            "Age Group": "75+",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Some college",
          },
        },
      ],

      ratingQuestions: [
        {
          id: "5-r-1",
          question:
            "How closely do you think this individual would represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r1",
            name: "Participant M",
            "Age Group": "30-44",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Master's degree",
          },
        },
        {
          id: "5-r-2",
          question:
            "How closely do you think this individual would represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r2",
            name: "Participant N",
            "Age Group": "60-74",
            Gender: "Male",
            "Living Area": "Rural",
            "Education Level": "High school or less",
          },
        },
        {
          id: "5-r-3",
          question:
            "How closely do you think this individual would represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r3",
            name: "Participant O",
            "Age Group": "18-29",
            Gender: "Non-binary",
            "Living Area": "Suburban",
            "Education Level": "Bachelor's degree",
          },
        },
        {
          id: "5-r-4",
          question:
            "How closely do you think this individual would represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r4",
            name: "Participant P",
            "Age Group": "45-59",
            Gender: "Female",
            "Living Area": "Small town",
            "Education Level": "Doctoral degree",
          },
        },
        {
          id: "5-r-5",
          question:
            "How closely do you think this individual would represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r5",
            name: "Participant Q",
            "Age Group": "30-44",
            Gender: "Male",
            "Living Area": "Urban",
            "Education Level": "Some college",
          },
        },
        {
          id: "5-r-6",
          question:
            "How closely do you think this individual would represent you in a climate change citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r6",
            name: "Participant R",
            "Age Group": "75+",
            Gender: "Female",
            "Living Area": "Remote rural",
            "Education Level": "Master's degree",
          },
        },
      ],

      rankingQuestions: [
        {
          id: "5-rank-1",
          question:
            "Rank the following candidates based on who would best represent your ideas and ideology in the climate change citizen assembly:",
          instructions:
            "Drag candidates to reorder them. Place the person who would represent you BEST at the top, and the person who would represent you LEAST at the bottom.",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidates: [
            {
              id: "rank1-c1",
              name: "Participant S",
              "Age Group": "18-29",
              Gender: "Female",
              "Living Area": "Urban",
              "Education Level": "Bachelor's degree",
            },
            {
              id: "rank1-c2",
              name: "Participant T",
              "Age Group": "45-59",
              Gender: "Male",
              "Living Area": "Suburban",
              "Education Level": "Master's degree",
            },
            {
              id: "rank1-c3",
              name: "Participant U",
              "Age Group": "30-44",
              Gender: "Non-binary",
              "Living Area": "Small town",
              "Education Level": "Some college",
            },
            {
              id: "rank1-c4",
              name: "Participant V",
              "Age Group": "60-74",
              Gender: "Male",
              "Living Area": "Rural",
              "Education Level": "High school or less",
            },
            {
              id: "rank1-c5",
              name: "Participant W",
              "Age Group": "30-44",
              Gender: "Female",
              "Living Area": "Urban",
              "Education Level": "Doctoral degree",
            },
          ],
        },
        {
          id: "5-rank-2",
          question:
            "Rank the following candidates based on who would best represent your ideas and ideology in the climate change citizen assembly:",
          instructions:
            "Drag candidates to reorder them. Place the person who would represent you BEST at the top, and the person who would represent you LEAST at the bottom.",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidates: [
            {
              id: "rank1b-c1",
              name: "Participant X",
              "Age Group": "60-74",
              Gender: "Male",
              "Living Area": "Rural",
              "Education Level": "Some college",
            },
            {
              id: "rank1b-c2",
              name: "Participant Y",
              "Age Group": "18-29",
              Gender: "Non-binary",
              "Living Area": "Urban",
              "Education Level": "Bachelor's degree",
            },
            {
              id: "rank1b-c3",
              name: "Participant Z",
              "Age Group": "45-59",
              Gender: "Female",
              "Living Area": "Suburban",
              "Education Level": "Master's degree",
            },
            {
              id: "rank1b-c4",
              name: "Participant AA",
              "Age Group": "30-44",
              Gender: "Male",
              "Living Area": "Small town",
              "Education Level": "Doctoral degree",
            },
            {
              id: "rank1b-c5",
              name: "Participant AB",
              "Age Group": "75+",
              Gender: "Female",
              "Living Area": "Remote rural",
              "Education Level": "High school or less",
            },
          ],
        },
        {
          id: "5-rank-3",
          question:
            "Rank the following candidates based on who would best represent your ideas and ideology in the climate change citizen assembly:",
          instructions:
            "Drag candidates to reorder them. Place the person who would represent you BEST at the top, and the person who would represent you LEAST at the bottom.",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidates: [
            {
              id: "rank1c-c1",
              name: "Participant AC",
              "Age Group": "30-44",
              Gender: "Female",
              "Living Area": "Urban",
              "Education Level": "Bachelor's degree",
            },
            {
              id: "rank1c-c2",
              name: "Participant AD",
              "Age Group": "60-74",
              Gender: "Male",
              "Living Area": "Rural",
              "Education Level": "Master's degree",
            },
            {
              id: "rank1c-c3",
              name: "Participant AE",
              "Age Group": "18-29",
              Gender: "Non-binary",
              "Living Area": "Suburban",
              "Education Level": "Some college",
            },
            {
              id: "rank1c-c4",
              name: "Participant AF",
              "Age Group": "45-59",
              Gender: "Female",
              "Living Area": "Small town",
              "Education Level": "Doctoral degree",
            },
            {
              id: "rank1c-c5",
              name: "Participant AG",
              "Age Group": "30-44",
              Gender: "Male",
              "Living Area": "Urban",
              "Education Level": "High school or less",
            },
          ],
        },
      ],

      attributeSelection: {
        id: "5-attr",
        question: "Select the top 5 most important demographic attributes",
        instructions:
          "From the list below, select the 5 demographic attributes that you think are most important for someone to share with you in order to have similar opinions or closely represent your ideology in a climate change citizen assembly.",
        maxSelection: 5,
        attributes: [
          "Age",
          "Gender",
          "Living Area (Urban/Rural)",
          "Education Level",
          "Income Level",
          "Employment Status",
          "Marital Status",
          "Parental Status",
          "Race/Ethnicity",
          "Religion",
          "Political Affiliation",
          "Home Ownership",
          "Length of Residency",
          "Military Service",
          "Disability Status",
          "Primary Language",
          "Immigration Status",
          "Occupation Type",
          "Community Involvement",
          "Environmental Concerns",
        ],
      },
    },
    {
      id: 6,
      type: "rankingSession",
      sessionId: 2,
      sessionTitle: "Climate Change Policy Citizen Assembly",
      instructionPage: {
        title: "Scenario 2: Climate Change Policy Citizen Assembly",
        fullDescription:
          "Now imagine a specialized citizen assembly is being formed to specifically address climate change policies in your region. This assembly will deliberate on issues such as renewable energy adoption, carbon emission reduction targets, environmental regulations, sustainable transportation, and climate adaptation strategies. The assembly's recommendations will directly influence local and regional climate policy.\n\nAgain, you have been selected but cannot participate. You can help choose who should represent your perspective on climate change policy. You will answer several questions about potential representatives.",
        continueButton: "Continue to Questions",
      },
      summary:
        "Climate Change Policy Citizen Assembly - renewable energy, emissions, environmental policy",
      binaryChoiceQuestions: [
        {
          id: "6-bc-1",
          question:
            "Which of these two individuals do you think would better represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc7-a",
            name: "Participant AA",
            "Age Group": "18-29",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Master's degree",
          },
          candidateB: {
            id: "bc7-b",
            name: "Participant AB",
            "Age Group": "60-74",
            Gender: "Male",
            "Living Area": "Rural",
            "Education Level": "Some college",
          },
        },
        {
          id: "6-bc-2",
          question:
            "Which of these two individuals do you think would better represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc8-a",
            name: "Participant AC",
            "Age Group": "30-44",
            Gender: "Non-binary",
            "Living Area": "Suburban",
            "Education Level": "Doctoral degree",
          },
          candidateB: {
            id: "bc8-b",
            name: "Participant AD",
            "Age Group": "45-59",
            Gender: "Female",
            "Living Area": "Small town",
            "Education Level": "Bachelor's degree",
          },
        },
        {
          id: "6-bc-3",
          question:
            "Which of these two individuals do you think would better represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc9-a",
            name: "Participant AE",
            "Age Group": "75+",
            Gender: "Male",
            "Living Area": "Remote rural",
            "Education Level": "High school or less",
          },
          candidateB: {
            id: "bc9-b",
            name: "Participant AF",
            "Age Group": "18-29",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Bachelor's degree",
          },
        },
        {
          id: "6-bc-4",
          question:
            "Which of these two individuals do you think would better represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc10-a",
            name: "Participant AG",
            "Age Group": "30-44",
            Gender: "Male",
            "Living Area": "Urban",
            "Education Level": "Master's degree",
          },
          candidateB: {
            id: "bc10-b",
            name: "Participant AH",
            "Age Group": "45-59",
            Gender: "Female",
            "Living Area": "Suburban",
            "Education Level": "Some college",
          },
        },
        {
          id: "6-bc-5",
          question:
            "Which of these two individuals do you think would better represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc11-a",
            name: "Participant AI",
            "Age Group": "60-74",
            Gender: "Non-binary",
            "Living Area": "Small town",
            "Education Level": "Doctoral degree",
          },
          candidateB: {
            id: "bc11-b",
            name: "Participant AJ",
            "Age Group": "30-44",
            Gender: "Female",
            "Living Area": "Rural",
            "Education Level": "Bachelor's degree",
          },
        },
        {
          id: "6-bc-6",
          question:
            "Which of these two individuals do you think would better represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidateA: {
            id: "bc12-a",
            name: "Participant AK",
            "Age Group": "18-29",
            Gender: "Male",
            "Living Area": "Suburban",
            "Education Level": "Master's degree",
          },
          candidateB: {
            id: "bc12-b",
            name: "Participant AL",
            "Age Group": "75+",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "High school or less",
          },
        },
      ],

      ratingQuestions: [
        {
          id: "6-r-1",
          question:
            "How closely do you think this individual would represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r7",
            name: "Participant AM",
            "Age Group": "30-44",
            Gender: "Female",
            "Living Area": "Urban",
            "Education Level": "Doctoral degree",
          },
        },
        {
          id: "6-r-2",
          question:
            "How closely do you think this individual would represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r8",
            name: "Participant AN",
            "Age Group": "60-74",
            Gender: "Male",
            "Living Area": "Rural",
            "Education Level": "Bachelor's degree",
          },
        },
        {
          id: "6-r-3",
          question:
            "How closely do you think this individual would represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r9",
            name: "Participant AO",
            "Age Group": "18-29",
            Gender: "Non-binary",
            "Living Area": "Suburban",
            "Education Level": "Some college",
          },
        },
        {
          id: "6-r-4",
          question:
            "How closely do you think this individual would represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r10",
            name: "Participant AP",
            "Age Group": "45-59",
            Gender: "Female",
            "Living Area": "Small town",
            "Education Level": "Master's degree",
          },
        },
        {
          id: "6-r-5",
          question:
            "How closely do you think this individual would represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r11",
            name: "Participant AQ",
            "Age Group": "30-44",
            Gender: "Male",
            "Living Area": "Urban",
            "Education Level": "Bachelor's degree",
          },
        },
        {
          id: "6-r-6",
          question:
            "How closely do you think this individual would represent you in a climate change policy citizen assembly?",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          scale: [
            "Not at all",
            "Weakly",
            "Somewhat",
            "Good Enough",
            "Very Well",
          ],

          candidate: {
            id: "r12",
            name: "Participant AR",
            "Age Group": "75+",
            Gender: "Female",
            "Living Area": "Remote rural",
            "Education Level": "High school or less",
          },
        },
      ],

      rankingQuestions: [
        {
          id: "6-rank-1",
          question:
            "Rank the following candidates based on who would best represent your ideas and ideology in the climate change policy citizen assembly:",
          instructions:
            "Drag candidates to reorder them. Place the person who would represent you BEST at the top, and the person who would represent you LEAST at the bottom.",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidates: [
            {
              id: "rank2-c1",
              name: "Participant AS",
              "Age Group": "18-29",
              Gender: "Female",
              "Living Area": "Urban",
              "Education Level": "Master's degree",
            },
            {
              id: "rank2-c2",
              name: "Participant AT",
              "Age Group": "45-59",
              Gender: "Male",
              "Living Area": "Suburban",
              "Education Level": "Doctoral degree",
            },
            {
              id: "rank2-c3",
              name: "Participant AU",
              "Age Group": "30-44",
              Gender: "Non-binary",
              "Living Area": "Small town",
              "Education Level": "Bachelor's degree",
            },
            {
              id: "rank2-c4",
              name: "Participant AV",
              "Age Group": "60-74",
              Gender: "Male",
              "Living Area": "Rural",
              "Education Level": "Some college",
            },
            {
              id: "rank2-c5",
              name: "Participant AW",
              "Age Group": "30-44",
              Gender: "Female",
              "Living Area": "Urban",
              "Education Level": "High school or less",
            },
          ],
        },
        {
          id: "6-rank-2",
          question:
            "Rank the following candidates based on who would best represent your ideas and ideology in the climate change policy citizen assembly:",
          instructions:
            "Drag candidates to reorder them. Place the person who would represent you BEST at the top, and the person who would represent you LEAST at the bottom.",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidates: [
            {
              id: "rank2b-c1",
              name: "Participant AX",
              "Age Group": "60-74",
              Gender: "Male",
              "Living Area": "Rural",
              "Education Level": "Bachelor's degree",
            },
            {
              id: "rank2b-c2",
              name: "Participant AY",
              "Age Group": "18-29",
              Gender: "Non-binary",
              "Living Area": "Urban",
              "Education Level": "Master's degree",
            },
            {
              id: "rank2b-c3",
              name: "Participant AZ",
              "Age Group": "45-59",
              Gender: "Female",
              "Living Area": "Suburban",
              "Education Level": "Doctoral degree",
            },
            {
              id: "rank2b-c4",
              name: "Participant BA",
              "Age Group": "30-44",
              Gender: "Male",
              "Living Area": "Small town",
              "Education Level": "Some college",
            },
            {
              id: "rank2b-c5",
              name: "Participant BB",
              "Age Group": "75+",
              Gender: "Female",
              "Living Area": "Remote rural",
              "Education Level": "High school or less",
            },
          ],
        },
        {
          id: "6-rank-3",
          question:
            "Rank the following candidates based on who would best represent your ideas and ideology in the climate change policy citizen assembly:",
          instructions:
            "Drag candidates to reorder them. Place the person who would represent you BEST at the top, and the person who would represent you LEAST at the bottom.",
          attributes: ["Age Group", "Gender", "Living Area", "Education Level"],
          candidates: [
            {
              id: "rank2c-c1",
              name: "Participant BC",
              "Age Group": "30-44",
              Gender: "Female",
              "Living Area": "Urban",
              "Education Level": "Master's degree",
            },
            {
              id: "rank2c-c2",
              name: "Participant BD",
              "Age Group": "60-74",
              Gender: "Male",
              "Living Area": "Rural",
              "Education Level": "Doctoral degree",
            },
            {
              id: "rank2c-c3",
              name: "Participant BE",
              "Age Group": "18-29",
              Gender: "Non-binary",
              "Living Area": "Suburban",
              "Education Level": "Bachelor's degree",
            },
            {
              id: "rank2c-c4",
              name: "Participant BF",
              "Age Group": "45-59",
              Gender: "Female",
              "Living Area": "Small town",
              "Education Level": "Some college",
            },
            {
              id: "rank2c-c5",
              name: "Participant BG",
              "Age Group": "30-44",
              Gender: "Male",
              "Living Area": "Urban",
              "Education Level": "High school or less",
            },
          ],
        },
      ],

      attributeSelection: {
        id: "6-attr",
        question: "Select the top 5 most important demographic attributes",
        instructions:
          "From the list below, select the 5 demographic attributes that you think are most important for someone to share with you in order to have similar opinions or closely represent your ideology in a climate change policy citizen assembly.",
        maxSelection: 5,
        attributes: [
          "Age",
          "Gender",
          "Living Area (Urban/Rural)",
          "Education Level",
          "Income Level",
          "Employment Status",
          "Marital Status",
          "Parental Status",
          "Race/Ethnicity",
          "Religion",
          "Political Affiliation",
          "Home Ownership",
          "Length of Residency",
          "Military Service",
          "Disability Status",
          "Primary Language",
          "Immigration Status",
          "Occupation Type",
          "Community Involvement",
          "Environmental Concerns",
        ],
      },
    },
  ],
};

export const ratingScaleLabels = [
  "Not at all",
  "Weakly",
  "Somewhat",
  "Good Enough",
  "Very Well",
];
