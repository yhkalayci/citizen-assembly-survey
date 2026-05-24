export interface DemographicQuestion {
  id: number;
  name: string;
  question: string;
  options?: string[] | null;
}

export interface Candidate {
  id: string;
  [key: string]: any; // Dynamic attributes
}

export interface PairwiseQuestion {
  id: number;
  candidate1: Candidate;
  candidate2: Candidate;
}

export interface RatingQuestion {
  id: number;
  candidate: Candidate;
  options: number[] | string[]; // scale options
}

export interface RankingQuestion {
  id: number;
  candidates: Candidate[];
}

export interface AttributeSelectionQuestion {
  id: number; // answer object id
  question_id: number; // question definition id
  text: string;
  options: string[];
}

export interface Topic {
  short_name: string;
  description: string;
  pairwise_questions: PairwiseQuestion[];
  rating_questions: RatingQuestion[];
  ranking_questions: RankingQuestion[];
  attribute_selection_questions: AttributeSelectionQuestion[];
}

export interface SurveyData {
  survey_session_id?: string;
  "demographic info": DemographicQuestion[];
  topics: Topic[];
}
