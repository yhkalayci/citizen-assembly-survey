from django.db import models

class Surveyer(models.Model):
    id = models.AutoField(primary_key=True)
    browser_id = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Surveyer {self.browser_id}"

class Topic(models.Model):
    tab_name = models.CharField(max_length=255)
    short_name = models.CharField(max_length=255)
    description = models.TextField()

    def __str__(self):
        return self.short_name

class Attributes(models.Model):
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    question = models.CharField(max_length=1024)
    topic = models.ForeignKey(Topic, on_delete=models.SET_NULL, null=True, blank=True)
    options = models.JSONField() # list of possible values

    def __str__(self):
        return self.name

class DemographicInfo(models.Model):
    surveyer = models.ForeignKey(Surveyer, on_delete=models.CASCADE)
    answers = models.JSONField() # key-value pairs of question_id to answer
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Demographics for {self.surveyer}"

class PairwiseComparison(models.Model):
    surveyer = models.ForeignKey(Surveyer, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    candidate1 = models.JSONField()
    candidate2 = models.JSONField()
    chosen_candidate_id = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pairwise for {self.surveyer} on {self.topic}"

class CandidateRating(models.Model):
    surveyer = models.ForeignKey(Surveyer, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    candidate = models.JSONField()
    rating = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Rating for {self.surveyer} on {self.topic}"

class CandidateRanking(models.Model):
    surveyer = models.ForeignKey(Surveyer, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    candidates = models.JSONField() # list of candidates
    ranking = models.JSONField(null=True, blank=True) # ordered list of candidate IDs
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Ranking for {self.surveyer} on {self.topic}"

class AttributeSelections(models.Model):
    surveyer = models.ForeignKey(Surveyer, on_delete=models.CASCADE)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    selected_attributes = models.JSONField(null=True, blank=True) # list of selected attribute names
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Attribute Selection for {self.surveyer} on {self.topic}"

class OpenEndedResponse(models.Model):
    surveyer = models.ForeignKey(Surveyer, on_delete=models.CASCADE)
    question = models.CharField(max_length=1024)
    answer = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Open-ended response for {self.surveyer}"

class Questions(models.Model):
    TYPE_CHOICES = [
        ('rating', 'Rating'),
        ('pairwise', 'Pairwise'),
        ('ranking', 'Ranking'),
        ('attribute_selection', 'Attribute Selection'),
    ]
    type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE)
    text = models.CharField(max_length=1024)
    count = models.IntegerField(default=1)
    options = models.JSONField(null=True, blank=True) # list of attribute names for attribute_selection
    
    def __str__(self):
        return f"{self.type} - {self.text[:50]}"

class Message(models.Model):
    # Change: added blank=True and null=True
    email = models.EmailField(blank=True, null=True) 
    subject = models.CharField(max_length=255)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        # Change: Handle cases where email might be None or empty
        sender = self.email if self.email else "Anonymous"
        return f"Message from {sender}: {self.subject}"
