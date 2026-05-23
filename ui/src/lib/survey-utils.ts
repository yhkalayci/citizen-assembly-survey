import { SurveyData, DemographicQuestion, Topic } from "@/polymet/data/types";

export function getVisibleDemographicQuestions(
  allQuestions: DemographicQuestion[],
  userCountry: string | null = "UK"
): DemographicQuestion[] {
  if (!allQuestions) return [];

  const assumedCountry = userCountry || "UK";

  return allQuestions.filter((q) => {
    const questionText = q.name || "";
    
    // Check for tags in question text
    const isUKQuestion = questionText.includes("UK");
    const isAUQuestion = questionText.includes("Australia");
    const isOtherQuestion = questionText.includes("Other");

    // Conditional Logic:
    // If it's a UK question, show only if country is United Kingdom
    if (isUKQuestion) return assumedCountry === "UK";
    
    // If it's an Australia question, show only if country is Australia
    if (isAUQuestion) return assumedCountry === "Australia";

    // If it's an "Other" question, show if country is answered and is NOT UK or Australia
    if (isOtherQuestion) {
      return assumedCountry !== "UK" && 
             assumedCountry !== "Australia";
    }

    // Always show general questions (those without specific country tags)
    return true;
  });
}

export function getTopicQuestionsCount(topic: Topic): number {
  if (!topic) return 0;
  return (
    (topic.pairwise_questions?.length || 0) +
    (topic.rating_questions?.length || 0) +
    (topic.ranking_questions?.length || 0) +
    (topic.attribute_selection_questions?.length || 0)
  );
}

export function getTotalQuestionsCount(
  surveyData: SurveyData | null,
  userCountry: string | null = "UK"
): number {
  if (!surveyData) return 0;

  const backgroundCount = getVisibleDemographicQuestions(
    surveyData["demographic info"] || [],
    userCountry
  ).length;

  const topicsCount = (surveyData.topics || []).reduce(
    (acc, topic) => acc + getTopicQuestionsCount(topic),
    0
  );

  return backgroundCount + topicsCount;
}
