from django.urls import path
from routeplanner.views import health, plan_route

urlpatterns = [path("api/health/", health), path("api/plan-route/", plan_route)]
