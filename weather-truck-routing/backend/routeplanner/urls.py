from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("plan-route/", views.plan_route, name="plan-route"),
    path("plan-route/<int:plan_id>/", views.get_plan, name="get-plan"),
]
