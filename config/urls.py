from django.contrib import admin
from django.urls import include, path

from transit import web

urlpatterns = [
    path("", web.index, name="home"),
    path("config.js", web.config_js, name="config-js"),
    path("admin/", admin.site.urls),
    path("api/", include("transit.urls")),
]
