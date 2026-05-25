import { SurveyData } from "@/polymet/data/types";
import { submitSurvey } from "@/lib/api";

const ANSWERS_KEY = "citizenAssemblySurveyAnswers";
const BROWSER_ID_KEY = "citizenAssemblyBrowserId";
export const COMPLETION_KEY = "citizenAssemblySurveyCompleted";

// Raw storage format (what's currently in localStorage)
interface RawStorageData {
  demographic_info: Record<number, string>;
  binaryChoice?: Record<number, string>;
  ratings?: Record<number, number>;
  rankings?: Record<number, string[]>;
  attributeSelection?: Record<number, string[]>;
  openEndedResponse?: string;
}

/**
 * Collects all survey responses from localStorage and formats them for submission
 */
export function collectSurveyResponses(surveyData: SurveyData): any | null {
  const saved = localStorage.getItem(ANSWERS_KEY);
  const browserId = localStorage.getItem(BROWSER_ID_KEY);
  
  if (!saved || !browserId) return null;

  const rawData: RawStorageData = JSON.parse(saved);
  
  // Format for backend SubmitSurveyView
  // Structure:
  // {
  //   "browser_id": "...",
  //   "demographic_info": { ... },
  //   "topics": {
  //      "topic_short_name": {
  //         "pairwise_comparisons": [{ "candidate1_id": "...", "candidate2_id": "...", "chosen_candidate_id": "..." }],
  //         "candidate_ratings": [{ "candidate_id": "...", "rating": ... }],
  //         "candidate_rankings": [{ "candidates": [...], "ranking": [...] }],
  //         "attribute_selections": [{ "id": ..., "selected_attributes": [...] }]
  //      }
  //   }
  // }

  const submission: any = {
    browser_id: browserId,
    demographic_info: rawData.demographic_info,
    open_ended_response: rawData.openEndedResponse || "",
    topics: {}
  };

  surveyData.topics.forEach(topic => {
    const topicData: any = {
        pairwise_comparisons: [],
        candidate_ratings: [],
        candidate_rankings: [],
        attribute_selections: []
    };

    // Pairwise
    topic.pairwise_questions.forEach(q => {
        const chosenId = rawData.binaryChoice?.[q.id];
        if (chosenId) {
            topicData.pairwise_comparisons.push({
                candidate1_id: q.candidate1.id,
                candidate2_id: q.candidate2.id,
                chosen_candidate_id: chosenId
            });
        }
    });

    // Ratings
    topic.rating_questions.forEach(q => {
        const rating = rawData.ratings?.[q.id];
        if (rating !== undefined) {
            topicData.candidate_ratings.push({
                candidate_id: q.candidate.id,
                rating: rating
            });
        }
    });

    // Rankings
    topic.ranking_questions.forEach(q => {
        const ranking = rawData.rankings?.[q.id];
        if (ranking) {
            // Send candidates list so backend can identify the question/object
            topicData.candidate_rankings.push({
                candidates: q.candidates,
                ranking: ranking
            });
        }
    });

    // Attributes
    topic.attribute_selection_questions.forEach(q => {
        const selected = rawData.attributeSelection?.[q.id]; // q.id is the answer object ID
        if (selected) {
            topicData.attribute_selections.push({
                id: q.id,
                selected_attributes: selected
            });
        }
    });

    submission.topics[topic.short_name] = topicData;
  });

  return submission;
}

/**
 * Submits the survey data to the server
 */
export async function submitSurveyData(
  submission: any
): Promise<any> {
  return await submitSurvey(submission);
}

/**
 * Downloads the submission data as a JSON file
 */
export function downloadSubmissionData(submission: any): void {
  const dataStr = JSON.stringify(submission, null, 2);
  const dataBlob = new Blob([dataStr], { type: "application/json" });
  const url = URL.createObjectURL(dataBlob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `survey-submission-${submission.browser_id}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

/**
 * Clears all survey data from localStorage
 */
export function clearSurveyData(): void {
  localStorage.removeItem(ANSWERS_KEY);
  localStorage.setItem(COMPLETION_KEY, "true");
  // Maybe keep browser ID? Or clear it too if we want fresh start.
  // localStorage.removeItem(BROWSER_ID_KEY); 
}
