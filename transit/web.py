"""Serves the frontend (single page in frontend/) and its runtime config.

The frontend is plain HTML/CSS/JS with no build step, so Django can serve it directly
(WhiteNoise serves the static files in production). One deploy = API + UI on one origin.
"""
import json

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from transit.auth import firebase_configured


@require_GET
def index(request):
    return render(request, "index.html")


def _firebase_web_config():
    cfg = {
        "apiKey": settings.FIREBASE_WEB_API_KEY,
        "authDomain": settings.FIREBASE_WEB_AUTH_DOMAIN,
        "projectId": settings.FIREBASE_WEB_PROJECT_ID,
        "appId": settings.FIREBASE_WEB_APP_ID,
    }
    return cfg if cfg["apiKey"] and cfg["projectId"] else None


@require_GET
@never_cache
def config_js(request):
    """window.APP_CONFIG for the frontend. Only public values go here (the Firebase web
    config is designed to be public; the service-account key never leaves the server)."""
    config = {
        "firebase": _firebase_web_config(),
        # Without Firebase, local dev can sign in as a fake user ("dev:<name>" token).
        "devLogin": settings.DEBUG and not firebase_configured(),
        "busEnabled": bool(settings.MTA_BUS_TIME_KEY),
        "refreshSeconds": 30,
    }
    body = f"window.APP_CONFIG = {json.dumps(config)};\n"
    return HttpResponse(body, content_type="application/javascript")
