import { SurveyData, DemographicQuestion, Topic } from "@/polymet/data/types";

export function getVisibleDemographicQuestions(
  allQuestions: DemographicQuestion[]
): DemographicQuestion[] {
  if (!allQuestions) return [];

  return allQuestions.filter((q) => {
    const name = q.name || "";
    // UK-only: drop Australia- and Other-tagged questions
    if (name.includes("Australia")) return false;
    if (name.includes("Other")) return false;
    return true;
  });
}

export function getTotalQuestionsCount(
  surveyData: SurveyData | null
): number {
  if (!surveyData) return 0;

  const backgroundCount = getVisibleDemographicQuestions(
    surveyData["demographic info"] || []
  ).length;

  const topicsCount = (surveyData.topics || []).reduce(
    (acc, topic) => acc + getTopicQuestionsCount(topic),
    0
  );

  return backgroundCount + topicsCount;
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


