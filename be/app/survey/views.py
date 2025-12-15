from django.utils import timezone
from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Surveyer, Topic, Attributes, Questions, DemographicInfo, PairwiseComparison, CandidateRating, CandidateRanking, AttributeSelections, Message
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import random
import uuid

# Create your views here.

def generate_random_candidate(attributes):
    candidate = {"id": str(uuid.uuid4())}
    for attr in attributes:
        if attr.options:
            candidate[attr.name] = random.choice(attr.options)
    return candidate

def create_survey(surveyer):
    topics = Topic.objects.all()
    attributes = Attributes.objects.all()
    
    # If no topics or attributes, we can't do much, but assuming they exist.
    # If attributes are empty, candidate generation might be empty, which is fine if that's the state.
    
    for topic in topics:
        questions = Questions.objects.filter(topic=topic)
        
        # If no questions defined for this topic, skip or maybe fallback to defaults?
        # Assuming questions are populated via populate_questions.py
        
        for question in questions:
            count = question.count
            
            if question.type == 'pairwise':
                for _ in range(count):
                    candidate1 = generate_random_candidate(attributes)
                    candidate2 = generate_random_candidate(attributes)
                    PairwiseComparison.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        candidate1=candidate1,
                        candidate2=candidate2
                    )
            
            elif question.type == 'rating':
                for _ in range(count):
                    candidate = generate_random_candidate(attributes)
                    CandidateRating.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        candidate=candidate,
                        rating=None # To be filled
                    )
            
            elif question.type == 'ranking':
                for _ in range(count):
                    candidates = [generate_random_candidate(attributes) for _ in range(5)]
                    CandidateRanking.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        candidates=candidates,
                        ranking=None # To be filled
                    )
            
            elif question.type == 'attribute_selection':
                # Generally count is 1 for attribute selection, but loop supports whatever configured
                for _ in range(count):
                    AttributeSelections.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        selected_attributes=None
                    )

@method_decorator(csrf_exempt, name='dispatch')
class StartSurveyView(APIView):
    authentication_classes = []
    permission_classes = []
    
    def post(self, request):
        browser_id = request.data.get('browser_id')
        if not browser_id:
            return Response({"error": "browser_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        surveyer = Surveyer.objects.create(browser_id=browser_id, started_at=timezone.now())
        
        # Create survey structure (questions/candidates) for this surveyer
        create_survey(surveyer)
        
        # Construct Response
        response_data = {
            "demographic info": [
                {
                    'question': attr.question,
                    'options': attr.options,
                    'id': attr.id # Adding ID might be useful for frontend
                } for attr in Attributes.objects.all()
            ],
            "topics": []
        }
        
        topics = Topic.objects.all()
        for topic in topics:
            topic_data = {
                'short_name': topic.short_name,
                'description': topic.description,
                'pairwise_questions': [],
                'rating_questions': [],
                'ranking_questions': [],
                'attribute_selection_questions': []
            }
            
            # Fetch created objects for this surveyer and topic
            pairwises = PairwiseComparison.objects.filter(surveyer=surveyer, topic=topic)
            for pw in pairwises:
                topic_data['pairwise_questions'].append({
                    'id': pw.id, # Need ID to submit answer
                    'candidate1': pw.candidate1,
                    'candidate2': pw.candidate2
                })
                
            ratings = CandidateRating.objects.filter(surveyer=surveyer, topic=topic)
            for r in ratings:
                topic_data['rating_questions'].append({
                    'id': r.id,
                    'candidate': r.candidate,
                    # options for rating not in model, maybe implicitly 1-5 or derived from somewhere?
                    # Prompt said: "'options': attribute.options" in rating_questions response structure.
                    # But attributes options are for demographic questions.
                    # "CandidateRating" model has 'rating: IntegerField'.
                    # I'll assume a standard scale or maybe it's configured elsewhere, but per prompt structure:
                    # 'rating_questions': [ ... 'options': attribute.options ] which is confusing.
                    # I will just use a default scale if not found.
                    'options': [1, 2, 3, 4, 5] 
                })

            rankings = CandidateRanking.objects.filter(surveyer=surveyer, topic=topic)
            for rk in rankings:
                topic_data['ranking_questions'].append({
                    'id': rk.id,
                    'candidates': rk.candidates
                })
            
            # Fetch attribute selection question definition
            # We assume there is at least one Question of type 'attribute_selection' for this topic in Questions model
            # OR we use the AttributeSelections object we created to link it?
            # The AttributeSelections object doesn't contain the options. The Questions model does.
            # So we fetch Questions.
            attr_questions = Questions.objects.filter(topic=topic, type='attribute_selection')
            for aq in attr_questions:
                # We also need the ID of the AttributeSelections object so the frontend can submit to it?
                # Or we just submit by topic?
                # The other types use the ID of the answer object (PairwiseComparison.id).
                # So let's find the AttributeSelections object for this surveyer/topic.
                attr_selection = AttributeSelections.objects.filter(surveyer=surveyer, topic=topic).first()
                if attr_selection:
                    topic_data['attribute_selection_questions'].append({
                        'id': attr_selection.id, # This is the answer ID
                        'question_id': aq.id, # This is the question definition ID
                        'text': aq.text,
                        'options': aq.options
                    })

            response_data['topics'].append(topic_data)
            
        return Response(response_data)

@method_decorator(csrf_exempt, name='dispatch')
class SubmitSurveyView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        data = request.data
        browser_id = data.get('browser_id')
        # Assuming we find the surveyer. In real app we might check ID from URL or auth.
        # Prompt says "UI sends post requests with surveyer id" - wait, prompt says "UI sends post requests with surveyer id and answers".
        # It also says structure has "browser_id": "some_browser_id".
        # I should look up by browser_id or if there's a surveyer ID passed. 
        # But browser_id is unique per user usually.
        # I'll look up the latest surveyer for this browser_id or assume browser_id maps to one active survey.
        # Let's assume browser_id identifies the surveyer.
        
        surveyer = get_object_or_404(Surveyer, browser_id=browser_id) # Get the surveyer instance
        surveyer.completed_at = timezone.now()
        surveyer.save()
        
        # Save Demographic Info
        demographic_info = data.get('demographic_info', {})
        if demographic_info:
             DemographicInfo.objects.create(surveyer=surveyer, answers=demographic_info)

        # Save Topic Answers
        topics_data = data.get('topics', {})
        # topics_data is a dict with topic_short_name as keys
        
        for topic_name, topic_answers in topics_data.items():
            # Try to find topic
            try:
                topic = Topic.objects.get(short_name=topic_name)
            except Topic.DoesNotExist:
                continue # Skip unknown topics
            
            # Pairwise
            pairwise_list = topic_answers.get('pairwise_comparisons', [])
            for pw_ans in pairwise_list:
                # Assuming we can identify which PairwiseComparison object this answer belongs to.
                # The prompt request structure:
                # { "candidate1_id": "...", "candidate2_id": "...", "chosen_candidate_id": "..." }
                # It doesn't send the PairwiseComparison object ID (PK). 
                # But we created them in StartSurveyView.
                # We need to find the matching object.
                # Matching by candidate IDs might be hard if JSONField matching is tricky.
                # Ideally the UI should send back the ID we sent it.
                # StartSurveyView returns 'id' in 'pairwise_questions'.
                # If the UI sends that ID back it would be easier.
                # The prompt "Submit Survey View" structure DOES NOT include the ID.
                # It has "candidate1_id", "candidate2_id".
                # This implies candidates have IDs (which I added in generate_random_candidate).
                # So I have to search for the PairwiseComparison that has these candidates.
                # This is inefficient but doable.
                
                c1_id = pw_ans.get('candidate1_id')
                c2_id = pw_ans.get('candidate2_id')
                chosen_id = pw_ans.get('chosen_candidate_id')
                
                # Find the PW object
                # We can filter by surveyer and topic, then iterate to match candidate IDs.
                pws = PairwiseComparison.objects.filter(surveyer=surveyer, topic=topic)
                for pw in pws:
                    if pw.candidate1.get('id') == c1_id and pw.candidate2.get('id') == c2_id:
                        pw.chosen_candidate_id = chosen_id
                        pw.save()
                        break

            # Ratings
            ratings_list = topic_answers.get('candidate_ratings', [])
            for r_ans in ratings_list:
                c_id = r_ans.get('candidate_id')
                rating_val = r_ans.get('rating')
                
                rs = CandidateRating.objects.filter(surveyer=surveyer, topic=topic)
                for r in rs:
                    if r.candidate.get('id') == c_id:
                        r.rating = rating_val
                        r.save()
                        break

            # Rankings
            rankings_list = topic_answers.get('candidate_rankings', [])
            for rk_ans in rankings_list:
                # { "candidates": [{}, ], "ranking": [1, 0, 2] }
                # "ranking": [1, 0, 2] indices or IDs?
                # Prompt says: "ranking: JSONField (ordered list of candidate IDs)" in model definition.
                # In Submit View structure: "ranking": [1, 0, 2] looks like indices or maybe IDs?
                # "ranking": [1, 0, 2] usually implies indices in the original list.
                # I will assume indices or IDs. If it's IDs, it's string. If int, maybe indices.
                # But model says "ordered list of candidate IDs".
                # I will save whatever is sent to the 'ranking' field as it's a JSONField.
                
                # To find the Ranking object, we look at candidates list?
                # Or we just assume one ranking per topic? Or match candidates.
                # If multiple rankings per topic, matching candidates is needed.
                input_candidates = rk_ans.get('candidates', [])
                ranking_val = rk_ans.get('ranking')
                
                # Construct set of IDs for matching
                input_ids = set(c.get('id') for c in input_candidates if c.get('id'))
                
                rks = CandidateRanking.objects.filter(surveyer=surveyer, topic=topic)
                for rk in rks:
                    db_ids = set(c.get('id') for c in rk.candidates if c.get('id'))
                    if input_ids == db_ids:
                        rk.ranking = ranking_val
                        rk.save()
                        break
            
            # Attribute Selections
            attr_list = topic_answers.get('attribute_selections', [])
            for attr_ans in attr_list:
                # { "id": ..., "selected_attributes": [...] }
                ans_id = attr_ans.get('id') # The AttributeSelections object ID
                selected = attr_ans.get('selected_attributes')
                
                if ans_id:
                    try:
                        attr_selection = AttributeSelections.objects.get(id=ans_id, surveyer=surveyer)
                        attr_selection.selected_attributes = selected
                        attr_selection.save()
                    except AttributeSelections.DoesNotExist:
                        pass

        return Response({"status": "success"}, status=status.HTTP_200_OK)

@method_decorator(csrf_exempt, name='dispatch')
class ContactMessageView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        email = request.data.get('email')
        subject = request.data.get('subject')
        message = request.data.get('message')
        
        if not email or not subject or not message:
            return Response({"error": "All fields are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        Message.objects.create(email=email, subject=subject, message=message)
        return Response({"status": "success"}, status=status.HTTP_201_CREATED)
