from django.contrib import admin

from transit import models


@admin.register(models.Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("route_id", "short_name", "long_name", "mode")
    list_filter = ("mode",)


@admin.register(models.Station)
class StationAdmin(admin.ModelAdmin):
    list_display = ("stop_id", "name", "lat", "lon")
    search_fields = ("stop_id", "name")


@admin.register(models.ServiceAlert)
class ServiceAlertAdmin(admin.ModelAdmin):
    list_display = ("alert_id", "alert_type", "mode", "is_active", "active_start")
    list_filter = ("mode", "is_active", "alert_type")
    search_fields = ("header",)


@admin.register(models.EquipmentOutage)
class EquipmentOutageAdmin(admin.ModelAdmin):
    list_display = ("equipment_code", "equipment_type", "station_name", "reason", "estimated_return", "is_upcoming")
    list_filter = ("equipment_type", "is_upcoming", "ada")


@admin.register(models.FeedStatus)
class FeedStatusAdmin(admin.ModelAdmin):
    list_display = ("name", "ok", "last_success", "entity_count")


admin.site.register(models.Equipment)
admin.site.register(models.UserProfile)
admin.site.register(models.Favorite)
