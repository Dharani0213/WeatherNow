from django.db import models
from django.contrib.auth.models import User

class WeatherHistory(models.Model):

    city = models.CharField(max_length=100)
    temperature = models.FloatField()
    humidity = models.IntegerField()
    wind_speed = models.FloatField()
    searched_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.city

class FavoriteCity(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="favorite_cities"
    )

    city = models.CharField(max_length=100)

    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "city")

    def __str__(self):
        return f"{self.user.username} - {self.city}"