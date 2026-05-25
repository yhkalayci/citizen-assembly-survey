from .models import (
    Surveyer,
    DemographicInfo,
    PairwiseComparison,
    CandidateRating,
    CandidateRanking,
    AttributeSelections,
    OpenEndedResponse,
)

def export_survey_data():
    """
    Exports survey data for all surveyors as a list of dictionaries.
    Each dictionary contains demographic info and responses for rating, pairwise, and ranking questions.
    """
    export_data = []
    surveyors = Surveyer.objects.all()

    for surveyor in surveyors:
        surveyor_data = {
            "browser_id": surveyor.browser_id, # Including ID for reference
            "demographic_info": {},
            "rating_responses": [],
            "pairwise_ranking_responses": [],
            "ranking_responses": [],
            "open_ended_response": None,
            # "attribute_selection_responses": [] # Optional, adding if needed later
        }

        # Demographic Info
        # Assuming one demographic info per surveyor, or taking the latest
        demo_info = DemographicInfo.objects.filter(surveyer=surveyor).last()
        if demo_info:
            surveyor_data["demographic_info"] = demo_info.answers

        # Pairwise Comparisons
        pairwise_comparisons = PairwiseComparison.objects.filter(surveyer=surveyor)
        for pc in pairwise_comparisons:
            surveyor_data["pairwise_ranking_responses"].append({
                "topic": pc.topic.short_name,
                "candidate1": pc.candidate1,
                "candidate2": pc.candidate2,
                "chosen_candidate_id": pc.chosen_candidate_id
            })

        # Candidate Ratings
        ratings = CandidateRating.objects.filter(surveyer=surveyor)
        for rating in ratings:
            surveyor_data["rating_responses"].append({
                "topic": rating.topic.short_name,
                "candidate": rating.candidate,
                "rating": rating.rating
            })

        # Candidate Rankings
        rankings = CandidateRanking.objects.filter(surveyer=surveyor)
        for ranking in rankings:
            surveyor_data["ranking_responses"].append({
                "topic": ranking.topic.short_name,
                "candidates": ranking.candidates,
                "ranking": ranking.ranking
            })

        open_ended_response = OpenEndedResponse.objects.filter(
            surveyer=surveyor
        ).last()
        if open_ended_response:
            surveyor_data["open_ended_response"] = {
                "question": open_ended_response.question,
                "answer": open_ended_response.answer,
                "created_at": open_ended_response.created_at.isoformat(),
                "updated_at": open_ended_response.updated_at.isoformat(),
            }

        export_data.append(surveyor_data)

    return export_data
