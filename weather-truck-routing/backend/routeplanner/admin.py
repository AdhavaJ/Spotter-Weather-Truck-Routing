from django.contrib import admin

from .models import RoutePlan


@admin.register(RoutePlan)
class RoutePlanAdmin(admin.ModelAdmin):
    list_display = ("id", "origin_query", "destination_query", "departure_time", "load_weight_lb", "created_at")
    readonly_fields = ("created_at",)
