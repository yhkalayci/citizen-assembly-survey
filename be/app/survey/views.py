from django.utils import timezone
from django.shortcuts import render
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Surveyer, Topic, Attributes, Questions, DemographicInfo, PairwiseComparison, CandidateRating, CandidateRanking, AttributeSelections, OpenEndedResponse, Message
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import random
import uuid

# Create your views here.

PARTY_ATTRIBUTE_NAME = "Political alignment-UK"
CLIMATE_CONCERN_ATTRIBUTE_NAME = "Climate Concern Level"
DEFAULT_PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT = 0.05
OPEN_ENDED_ATTRIBUTES_QUESTION = (
    "Are there any other attributes that would help measure how well someone "
    "represents you in a citizens' assembly, either on climate change or in "
    "general? Please share any suggestions."
)

CONCERN_LEVELS = [
    "Not at all",
    "Not Very Concerned",
    "Fairly Concerned",
    "Very Concerned",
]

PARTY_OPTIONS = [
    "Conservative",
    "Green",
    "Labour",
    "Liberal Democrat",
    "Plaid Cymru",
    "Reform",
    "Scottish National Party",
    "Other/ None of the above",
]

# Exact counts produced by analysis/compute_party_climate_heatmap_counts.py,
# mirroring the row-normalized heatmap generation for
# ../heatmap_party_climate_concern.png.
PARTY_CLIMATE_CONCERN_COUNTS = {
    "Conservative": {
        "Not at all": 4,
        "Not Very Concerned": 42,
        "Fairly Concerned": 87,
        "Very Concerned": 50,
    },
    "Green": {
        "Not at all": 1,
        "Not Very Concerned": 2,
        "Fairly Concerned": 51,
        "Very Concerned": 113,
    },
    "Labour": {
        "Not at all": 4,
        "Not Very Concerned": 35,
        "Fairly Concerned": 168,
        "Very Concerned": 165,
    },
    "Liberal Democrat": {
        "Not at all": 0,
        "Not Very Concerned": 11,
        "Fairly Concerned": 71,
        "Very Concerned": 45,
    },
    "Plaid Cymru": {
        "Not at all": 0,
        "Not Very Concerned": 2,
        "Fairly Concerned": 3,
        "Very Concerned": 6,
    },
    "Reform": {
        "Not at all": 26,
        "Not Very Concerned": 56,
        "Fairly Concerned": 71,
        "Very Concerned": 27,
    },
    "Scottish National Party": {
        "Not at all": 3,
        "Not Very Concerned": 2,
        "Fairly Concerned": 18,
        "Very Concerned": 10,
    },
    "Other/ None of the above": {
        "Not at all": 9,
        "Not Very Concerned": 32,
        "Fairly Concerned": 64,
        "Very Concerned": 36,
    },
}


def get_session_uuid(surveyer):
    # Create a stable UUID based on the surveyer's unique properties
    unique_string = f"{surveyer.id}-{surveyer.created_at.isoformat()}"
    return str(uuid.uuid5(uuid.NAMESPACE_OID, unique_string))


def weighted_choice(weight_map):
    positive_items = [(value, weight) for value, weight in weight_map.items() if weight > 0]
    if not positive_items:
        return random.choice(list(weight_map.keys()))

    total = sum(weight for _, weight in positive_items)
    threshold = random.uniform(0, total)
    cumulative = 0
    for value, weight in positive_items:
        cumulative += weight
        if threshold <= cumulative:
            return value

    return positive_items[-1][0]


def get_party_climate_uniform_mixture_weight():
    weight = getattr(
        settings,
        "PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT",
        DEFAULT_PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT,
    )
    if not 0 <= weight <= 1:
        raise ValueError("PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT must be between 0 and 1.")
    return weight


def iter_party_climate_pairs():
    for party in PARTY_OPTIONS:
        for concern in CONCERN_LEVELS:
            yield party, concern


def get_party_climate_joint_distribution(mixture_weight=None):
    """Return a smoothed joint party x concern distribution.

    The distribution is a convex mixture of the empirical joint distribution and
    an independent uniform distribution over party-concern pairs.
    """
    if mixture_weight is None:
        mixture_weight = get_party_climate_uniform_mixture_weight()
    if not 0 <= mixture_weight <= 1:
        raise ValueError("mixture_weight must be between 0 and 1.")

    total_count = sum(
        PARTY_CLIMATE_CONCERN_COUNTS[party][concern]
        for party, concern in iter_party_climate_pairs()
    )
    uniform_probability = 1 / (len(PARTY_OPTIONS) * len(CONCERN_LEVELS))

    return {
        (party, concern): (
            (1 - mixture_weight)
            * PARTY_CLIMATE_CONCERN_COUNTS[party][concern]
            / total_count
        )
        + (mixture_weight * uniform_probability)
        for party, concern in iter_party_climate_pairs()
    }


def sample_party_concern_pair(eligible_pairs=None, mixture_weight=None):
    joint_distribution = get_party_climate_joint_distribution(mixture_weight)
    if eligible_pairs is None:
        eligible_pairs = list(joint_distribution.keys())
    else:
        eligible_pairs = list(eligible_pairs)

    weights = {
        pair: joint_distribution[pair]
        for pair in eligible_pairs
        if pair in joint_distribution
    }
    if not weights:
        return random.choice(list(joint_distribution.keys()))

    return weighted_choice(weights)


def sample_concern_for_party(party, excluded_concern=None):
    if party not in PARTY_CLIMATE_CONCERN_COUNTS:
        options = [c for c in CONCERN_LEVELS if c != excluded_concern]
        return random.choice(options or CONCERN_LEVELS)

    eligible_pairs = [
        (party, concern)
        for concern in CONCERN_LEVELS
        if concern != excluded_concern
    ]
    _, concern = sample_party_concern_pair(eligible_pairs)
    return concern


def sample_party_for_concern(concern, excluded_party=None):
    if concern not in CONCERN_LEVELS:
        options = [p for p in PARTY_OPTIONS if p != excluded_party]
        return random.choice(options or PARTY_OPTIONS)

    eligible_pairs = [
        (party, concern)
        for party in PARTY_OPTIONS
        if party != excluded_party
    ]
    party, _ = sample_party_concern_pair(eligible_pairs)
    return party


def get_party_concern_eligible_pairs(
    participant_party,
    participant_concern,
    party_same,
    concern_same,
):
    return [
        (party, concern)
        for party, concern in iter_party_climate_pairs()
        if (party == participant_party) == party_same
        and (concern == participant_concern) == concern_same
    ]


def get_participant_answer_by_attribute(attributes, participant_answers, attribute_name):
    if not participant_answers:
        return None

    for attr in attributes:
        if attr.name != attribute_name:
            continue
        return participant_answers.get(str(attr.id)) or participant_answers.get(attr.id)

    return None


def get_forced_party_and_concern(attributes, participant_answers):
    participant_party = get_participant_answer_by_attribute(
        attributes,
        participant_answers,
        PARTY_ATTRIBUTE_NAME,
    )
    participant_concern = get_participant_answer_by_attribute(
        attributes,
        participant_answers,
        CLIMATE_CONCERN_ATTRIBUTE_NAME,
    )

    if (
        participant_party not in PARTY_CLIMATE_CONCERN_COUNTS
        or participant_concern not in CONCERN_LEVELS
    ):
        return None, None

    party_same = random.random() < 0.5
    concern_same = random.random() < 0.5

    eligible_pairs = get_party_concern_eligible_pairs(
        participant_party,
        participant_concern,
        party_same,
        concern_same,
    )
    return sample_party_concern_pair(eligible_pairs)


def generate_random_candidate(attributes, participant_answers=None):
    candidate = {"id": str(uuid.uuid4())}
    forced_party, forced_concern = get_forced_party_and_concern(
        attributes,
        participant_answers,
    )

    for attr in attributes:
        if attr.options:
            if attr.name == PARTY_ATTRIBUTE_NAME and forced_party:
                candidate[attr.name] = forced_party
                continue

            if attr.name == CLIMATE_CONCERN_ATTRIBUTE_NAME and forced_concern:
                candidate[attr.name] = forced_concern
                continue

            t_i = None
            if participant_answers:
                t_i = participant_answers.get(str(attr.id)) or participant_answers.get(attr.id)
            
            options = attr.options
            if attr.name.find("Disability") != -1:
                options = [o for o in options if o != "Prefer not to say"]
            if attr.name.find("Gender") == -1:
                options = [o for o in options if o != "Other"]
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


def has_generated_survey_questions(survey_data):
    return any(
        topic.get("pairwise_questions")
        or topic.get("rating_questions")
        or topic.get("ranking_questions")
        or topic.get("attribute_selection_questions")
        for topic in survey_data.get("topics", [])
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
             if has_generated_survey_questions(data):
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

        open_ended_response = data.get('open_ended_response', '')
        OpenEndedResponse.objects.update_or_create(
            surveyer=surveyer,
            defaults={
                'question': OPEN_ENDED_ATTRIBUTES_QUESTION,
                'answer': open_ended_response or '',
            },
        )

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
