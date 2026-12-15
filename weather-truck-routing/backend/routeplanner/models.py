from django.db import models


class RoutePlan(models.Model):
    """
    Persists each planning request and its computed result. Not required for
    the frontend to function (the POST response already contains everything
    needed to render), but it gives the app a durable record -- useful for
    the GET /api/plan-route/<id>/ retrieval endpoint, and for demonstrating
    that the backend is a real persistence layer rather than a stateless
    proxy over the three external APIs.
    """

    origin_query = models.CharField(max_length=255)
    destination_query = models.CharField(max_length=255)
    origin_name = models.CharField(max_length=500)
    destination_name = models.CharField(max_length=500)
    departure_time = models.DateTimeField()
    load_weight_lb = models.FloatField()

    recommended_route_index = models.PositiveSmallIntegerField()
    result_json = models.JSONField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.origin_query} -> {self.destination_query} @ {self.departure_time:%Y-%m-%d %H:%M}"
