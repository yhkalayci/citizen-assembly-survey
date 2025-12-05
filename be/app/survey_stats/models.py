from django.db import models

class Statistics(models.Model):
    date = models.DateTimeField(auto_now_add=True)
    data = models.JSONField()

    def __str__(self):
        return f"Statistics for {self.date}"
