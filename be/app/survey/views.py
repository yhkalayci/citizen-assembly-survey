from django.utils import timezone
from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Surveyer, Topic, Attributes, Questions, DemographicInfo, PairwiseComparison, CandidateRating, CandidateRanking, AttributeSelections, Message, LotteryParticipant
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from .serializers import LotteryParticipantSerializer
import random
import uuid

# Create your views here.

def get_session_uuid(surveyer):
    # Create a stable UUID based on the surveyer's unique properties
    unique_string = f"{surveyer.id}-{surveyer.created_at.isoformat()}"
    return str(uuid.uuid5(uuid.NAMESPACE_OID, unique_string))

def generate_random_candidate(attributes, participant_answers=None):
    candidate = {"id": str(uuid.uuid4())}
    for attr in attributes:
        if attr.options:
            t_i = None
            if participant_answers:
                t_i = participant_answers.get(str(attr.id)) or participant_answers.get(attr.id)
            
            options = attr.options
            if attr.name.find("Disability") != -1:
                options = [o for o in options if o != "Prefer not to say"]
            if attr.name.find("Gender") == -1:
                options = [o for o in options if o.find("Other") == -1]
            selected_value = None
            
            if t_i and t_i in options:
                if random.random() < 0.5:
                    selected_value = t_i
                else:
                    other_options = [o for o in options if o != t_i]
                    if other_options:
                        selected_value = random.choice(other_options)
                    else:
                        selected_value = t_i
            else:
                selected_value = random.choice(options)
            
            candidate[attr.name] = selected_value
    return candidate

def create_survey(surveyer):
    # Check if survey data already exists for this surveyer to prevent duplicates
    if (PairwiseComparison.objects.filter(surveyer=surveyer).exists() or
        CandidateRating.objects.filter(surveyer=surveyer).exists() or
        CandidateRanking.objects.filter(surveyer=surveyer).exists() or
        AttributeSelections.objects.filter(surveyer=surveyer).exists()):
        return

    topics = Topic.objects.all().order_by('id')
    attributes = Attributes.objects.all().order_by('id')
    
    # Fetch participant answers
    try:
        demo_info = DemographicInfo.objects.filter(surveyer=surveyer).latest('created_at')
        participant_answers = demo_info.answers
    except DemographicInfo.DoesNotExist:
        participant_answers = None
    
    for topic in topics:
        # Filter attributes: Global attributes (topic is None) OR attributes specific to this topic
        topic_attributes = [a for a in attributes if a.topic is None or a.topic == topic]
        questions = Questions.objects.filter(topic=topic)
        
        for question in questions:
            count = question.count
            
            if question.type == 'pairwise':
                for _ in range(count):
                    candidate1 = generate_random_candidate(topic_attributes, participant_answers)
                    candidate2 = generate_random_candidate(topic_attributes, participant_answers)
                    PairwiseComparison.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        candidate1=candidate1,
                        candidate2=candidate2
                    )
            
            elif question.type == 'rating':
                for _ in range(count):
                    candidate = generate_random_candidate(topic_attributes, participant_answers)
                    CandidateRating.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        candidate=candidate,
                        rating=None 
                    )
            
            elif question.type == 'ranking':
                for _ in range(count):
                    candidates = [generate_random_candidate(topic_attributes, participant_answers) for _ in range(5)]
                    CandidateRanking.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        candidates=candidates,
                        ranking=None 
                    )
            
            elif question.type == 'attribute_selection':
                for _ in range(count):
                    AttributeSelections.objects.create(
                        surveyer=surveyer,
                        topic=topic,
                        selected_attributes=None
                    )

def construct_survey_data(surveyer):
    response_data = {
        "survey_session_id": get_session_uuid(surveyer),
        "demographic info": [
            {
                'question': attr.question,
                'options': attr.options,
                'id': attr.id,
                'name': attr.name,
                'topic_id': attr.topic.id if attr.topic else None
            } for attr in Attributes.objects.all().order_by('id')
        ],
        "topics": []
    }
    
    topics = Topic.objects.all().order_by('id')
    for topic in topics:
        topic_data = {
            'id': topic.id,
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
                'id': pw.id, 
                'candidate1': pw.candidate1,
                'candidate2': pw.candidate2
            })
            
        ratings = CandidateRating.objects.filter(surveyer=surveyer, topic=topic)
        for r in ratings:
            topic_data['rating_questions'].append({
                'id': r.id,
                'candidate': r.candidate,
                'options': [1, 2, 3, 4, 5] 
            })

        rankings = CandidateRanking.objects.filter(surveyer=surveyer, topic=topic)
        for rk in rankings:
            topic_data['ranking_questions'].append({
                'id': rk.id,
                'candidates': rk.candidates
            })
        
        attr_questions = Questions.objects.filter(topic=topic, type='attribute_selection')
        for aq in attr_questions:
            attr_selection = AttributeSelections.objects.filter(surveyer=surveyer, topic=topic).first()
            if attr_selection:
                topic_data['attribute_selection_questions'].append({
                    'id': attr_selection.id, 
                    'question_id': aq.id, 
                    'text': aq.text,
                    'options': aq.options
                })

        response_data['topics'].append(topic_data)
        
    return response_data

@method_decorator(csrf_exempt, name='dispatch')
class StartSurveyView(APIView):
    authentication_classes = []
    permission_classes = []
    
    def post(self, request):
        browser_id = request.data.get('browser_id')
        if not browser_id:
            return Response({"error": "browser_id is required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Check for existing surveyer
        surveyer = Surveyer.objects.filter(browser_id=browser_id).order_by('-created_at').first()
        
        if surveyer:
             # Check if it has generated data
             data = construct_survey_data(surveyer)
             if data.get('topics') and len(data['topics']) > 0:
                 return Response(data)
        
        if not surveyer:
            surveyer = Surveyer.objects.create(browser_id=browser_id, started_at=timezone.now())
        
        # Only return demographic info, do not generate random parts yet
        response_data = {
            "survey_session_id": get_session_uuid(surveyer),
            "demographic info": [
                {
                    'question': attr.question,
                    'options': attr.options,
                    'id': attr.id,
                    'name': attr.name,
                    'topic_id': attr.topic.id if attr.topic else None
                } for attr in Attributes.objects.all().order_by('id')
            ],
            "topics": []
        }
            
        return Response(response_data)

@method_decorator(csrf_exempt, name='dispatch')
class SaveDemographicsView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        browser_id = request.data.get('browser_id')
        demographic_info = request.data.get('demographic_info')
        
        try:
            surveyer = Surveyer.objects.filter(browser_id=browser_id).latest('created_at')
        except Surveyer.DoesNotExist:
            return Response({"error": "Surveyer not found"}, status=status.HTTP_404_NOT_FOUND)
        
        # Save Demographic Info
        if demographic_info:
             DemographicInfo.objects.create(surveyer=surveyer, answers=demographic_info)
        
        # Generate survey structure (questions/candidates) for this surveyer
        create_survey(surveyer)
        
        # Construct full response with generated data
        response_data = construct_survey_data(surveyer)
        
        return Response(response_data)

@method_decorator(csrf_exempt, name='dispatch')
class SubmitSurveyView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        data = request.data
        browser_id = data.get('browser_id')
        
        try:
            surveyer = Surveyer.objects.filter(browser_id=browser_id).latest('created_at')
        except Surveyer.DoesNotExist:
            return Response({"error": "Surveyer not found"}, status=status.HTTP_404_NOT_FOUND)

        surveyer.completed_at = timezone.now()
        surveyer.save()
        
        # Save Demographic Info (if sent again, though ideally handled in phase 1)
        demographic_info = data.get('demographic_info', {})
        if demographic_info:
             DemographicInfo.objects.create(surveyer=surveyer, answers=demographic_info)

        # Save Topic Answers
        topics_data = data.get('topics', {})
        
        for topic_name, topic_answers in topics_data.items():
            try:
                topic = Topic.objects.get(short_name=topic_name)
            except Topic.DoesNotExist:
                continue 
            
            # Pairwise
            pairwise_list = topic_answers.get('pairwise_comparisons', [])
            for pw_ans in pairwise_list:
                c1_id = pw_ans.get('candidate1_id')
                c2_id = pw_ans.get('candidate2_id')
                chosen_id = pw_ans.get('chosen_candidate_id')
                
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
                input_candidates = rk_ans.get('candidates', [])
                ranking_val = rk_ans.get('ranking')
                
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
                ans_id = attr_ans.get('id') 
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
        
        if not subject or not message:
            return Response({"error": "Subject and Message fields are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        Message.objects.create(email=email, subject=subject, message=message)
        return Response({"status": "success"}, status=status.HTTP_201_CREATED)

@method_decorator(csrf_exempt, name='dispatch')
class LotteryParticipationView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        browser_id = request.data.get('browser_id')
        if not browser_id:
            return Response({"error": "browser_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            surveyer = Surveyer.objects.filter(browser_id=browser_id).latest('created_at')
            if not surveyer.completed_at:
                return Response({"error": "Survey not completed. Please complete the survey first."}, status=status.HTTP_400_BAD_REQUEST)
        except Surveyer.DoesNotExist:
             return Response({"error": "Surveyer not found"}, status=status.HTTP_404_NOT_FOUND)

        if LotteryParticipant.objects.filter(surveyer=surveyer).exists():
            return Response({"status": "success"}, status=status.HTTP_200_OK)

        serializer = LotteryParticipantSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(surveyer=surveyer)
            return Response({"status": "success"}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
