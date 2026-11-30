from django.urls import path

from transit import views

urlpatterns = [
    path("health", views.health, name="health"),
    path("status", views.status, name="status"),
    path("routes", views.routes, name="routes"),
    path("routes/<str:route_id>/stops", views.route_stops, name="route-stops"),
    path("stations", views.stations, name="stations"),
    path("stations/nearby", views.nearby, name="stations-nearby"),
    path("map", views.map_data, name="map"),
    path("bus/arrivals", views.bus_arrivals, name="bus-arrivals"),
    path("arrivals", views.arrivals, name="arrivals"),
    path("alerts", views.alerts, name="alerts"),
    path("accessibility", views.accessibility, name="accessibility"),
    path("route", views.plan_route, name="plan-route"),
    path("me", views.me, name="me"),
    path("me/favorites", views.favorites, name="favorites"),
    path("me/favorites/<int:favorite_id>", views.favorite_detail, name="favorite-detail"),
    path("me/alerts", views.my_alerts, name="my-alerts"),
]
