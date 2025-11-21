/**
 * SURVEY SUBMISSION FORMAT DOCUMENTATION
 * =====================================
 *
 * This document explains the complete structure of survey submission data.
 * All survey responses are collected and formatted into a comprehensive JSON structure
 * that can be submitted to a backend API or downloaded for analysis.
 */

export interface SubmissionFormatDocumentation {
  overview: string;
  structure: string;
  example: string;
}

export const submissionFormatDoc: SubmissionFormatDocumentation = {
  overview: `
The survey submission format is designed to capture all participant responses
in a structured, analyzable format. Each submission includes:

1. Metadata (submission ID, timestamp, completion time)
2. Background question responses
3. Ranking session responses (for each scenario)
   - Binary choice questions
   - Rating questions
   - Ranking questions
   - Attribute selection

All data is keyed by question IDs for easy lookup and analysis.
  `,

  structure: `
SurveySubmission {
  metadata: {
    submissionId: string          // Unique identifier for this submission
    timestamp: string              // ISO 8601 timestamp of submission
    surveyVersion: string          // Version of the survey (e.g., "1.0")
    completionTime: number         // Time taken in seconds
  }
  
  backgroundQuestions: BackgroundResponse[] {
    questionId: number             // Question ID (1-4)
    question: string               // The question text
    answer: string                 // Selected answer
  }
  
  rankingSessions: RankingSessionResponse[] {
    sessionId: number              // Session ID (1 or 2)
    sessionTitle: string           // e.g., "General Recurring Citizen Assembly"
    
    binaryChoiceResponses: BinaryChoiceResponse[] {
      questionId: string           // e.g., "5-bc-1"
      question: string             // The question text
      selectedCandidateId: string  // ID of chosen candidate
      candidateAId: string         // ID of first option
      candidateBId: string         // ID of second option
    }
    
    ratingResponses: RatingResponse[] {
      questionId: string           // e.g., "5-r-1"
      question: string             // The question text
      candidateId: string          // ID of candidate being rated
      rating: number               // Rating value (1-5)
      ratingLabel: string          // Label (e.g., "Very Well")
    }
    
    rankingResponses: RankingResponse[] {
      questionId: string           // e.g., "5-rank-1"
      question: string             // The question text
      rankedCandidateIds: string[] // Ordered array (best to worst)
    }
    
    attributeSelection: AttributeSelectionResponse {
      questionId: string           // e.g., "5-attr"
      question: string             // The question text
      selectedAttributes: string[] // Array of 5 selected attributes
    }
  }
}
  `,

  example: `
{
  "metadata": {
    "submissionId": "survey-1234567890-abc123def",
    "timestamp": "2024-01-15T14:30:00.000Z",
    "surveyVersion": "1.0",
    "completionTime": 1800
  },
  "backgroundQuestions": [
    {
      "questionId": 1,
      "question": "What is your age group?",
      "answer": "30-44"
    },
    {
      "questionId": 2,
      "question": "What is your gender?",
      "answer": "Female"
    },
    {
      "questionId": 3,
      "question": "What type of area do you live in?",
      "answer": "Urban (Large city)"
    },
    {
      "questionId": 4,
      "question": "What is your highest level of education?",
      "answer": "Bachelor's degree"
    }
  ],
  "rankingSessions": [
    {
      "sessionId": 1,
      "sessionTitle": "General Recurring Citizen Assembly",
      "binaryChoiceResponses": [
        {
          "questionId": "5-bc-1",
          "question": "Binary choice question 1 for General Recurring Citizen Assembly",
          "selectedCandidateId": "bc1-a",
          "candidateAId": "bc1-a",
          "candidateBId": "bc1-b"
        }
        // ... 5 more binary choice responses
      ],
      "ratingResponses": [
        {
          "questionId": "5-r-1",
          "question": "Rating question 1 for General Recurring Citizen Assembly",
          "candidateId": "r1",
          "rating": 4,
          "ratingLabel": "Good Enough"
        }
        // ... 5 more rating responses
      ],
      "rankingResponses": [
        {
          "questionId": "5-rank-1",
          "question": "Ranking question 1 for General Recurring Citizen Assembly",
          "rankedCandidateIds": [
            "rank1-c3",
            "rank1-c1",
            "rank1-c5",
            "rank1-c2",
            "rank1-c4"
          ]
        }
        // ... 2 more ranking responses
      ],
      "attributeSelection": {
        "questionId": "5-attr",
        "question": "Select top 5 demographic attributes for General Recurring Citizen Assembly",
        "selectedAttributes": [
          "Age",
          "Education Level",
          "Living Area (Urban/Rural)",
          "Political Affiliation",
          "Income Level"
        ]
      }
    },
    {
      "sessionId": 2,
      "sessionTitle": "Climate Change Policy Citizen Assembly",
      // ... same structure as session 1
    }
  ]
}
  `,
};

/**
 * USAGE EXAMPLES
 * ==============
 */

// Example 1: Collecting survey responses
// import { collectSurveyResponses } from '@/polymet/data/submission-utils';
// const submission = collectSurveyResponses();

// Example 2: Submitting to API
// import { submitSurveyData } from '@/polymet/data/submission-utils';
// const result = await submitSurveyData(submission);

// Example 3: Downloading as JSON
// import { downloadSubmissionData } from '@/polymet/data/submission-utils';
// downloadSubmissionData(submission);

// Example 4: Analyzing responses
// submission.rankingSessions.forEach(session => {
//   console.log(`Session: ${session.sessionTitle}`);
//   console.log(`Binary choices: ${session.binaryChoiceResponses.length}`);
//   console.log(`Ratings: ${session.ratingResponses.length}`);
//   console.log(`Rankings: ${session.rankingResponses.length}`);
// });

/**
 * API INTEGRATION
 * ===============
 *
 * To integrate with a backend API, update the submitSurveyData function
 * in submission-utils.ts to make a real HTTP request:
 *
 * export async function submitSurveyData(submission: SurveySubmission) {
 *   const response = await fetch('/api/survey/submit', {
 *     method: 'POST',
 *     headers: {
 *       'Content-Type': 'application/json',
 *       'Authorization': 'Bearer YOUR_TOKEN'
 *     },
 *     body: JSON.stringify(submission)
 *   });
 *
 *   if (!response.ok) {
 *     throw new Error('Submission failed');
 *   }
 *
 *   return response.json();
 * }
 */

/**
 * DATA ANALYSIS TIPS
 * ==================
 *
 * 1. Background Demographics:
 *    - Use backgroundQuestions array to segment participants
 *    - Cross-reference with ranking preferences
 *
 * 2. Binary Choice Analysis:
 *    - Compare selectedCandidateId with candidate demographics
 *    - Calculate preference patterns across sessions
 *
 * 3. Rating Analysis:
 *    - Analyze rating distributions (1-5 scale)
 *    - Compare ratings across different candidate profiles
 *
 * 4. Ranking Analysis:
 *    - Use rankedCandidateIds to understand preference ordering
 *    - Calculate correlation between rankings and demographics
 *
 * 5. Attribute Selection:
 *    - Identify most valued demographic attributes
 *    - Compare attribute preferences between scenarios
 */

export default submissionFormatDoc;
