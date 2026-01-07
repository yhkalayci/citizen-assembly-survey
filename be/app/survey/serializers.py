from rest_framework import serializers
from .models import Surveyer, Topic, Attributes, DemographicInfo, PairwiseComparison, CandidateRating, CandidateRanking, Questions, Message, LotteryParticipant

class SurveyerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Surveyer
        fields = '__all__'

class TopicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Topic
        fields = '__all__'

class AttributesSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attributes
        fields = '__all__'

class DemographicInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = DemographicInfo
        fields = '__all__'

class PairwiseComparisonSerializer(serializers.ModelSerializer):
    class Meta:
        model = PairwiseComparison
        fields = '__all__'

class CandidateRatingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CandidateRating
        fields = '__all__'

class CandidateRankingSerializer(serializers.ModelSerializer):
    class Meta:
        model = CandidateRanking
        fields = '__all__'

class QuestionsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Questions
        fields = '__all__'


class MessageSerializer(serializers.ModelSerializer):
    # If you defined this manually, ensure required=False
    email = serializers.EmailField(required=False, allow_null=True, allow_blank=True)

    class Meta:
        model = Message
        fields = ['email', 'subject', 'message']

class LotteryParticipantSerializer(serializers.ModelSerializer):
    class Meta:
        model = LotteryParticipant
        fields = '__all__'
        read_only_fields = ['surveyer']
