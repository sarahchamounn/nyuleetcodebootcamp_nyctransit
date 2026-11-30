"""Thin HTTP client for MTA feeds. All network access goes through here."""
import requests
from django.conf import settings
from google.transit import gtfs_realtime_pb2

TIMEOUT_SECONDS = 15
USER_AGENT = "nyc-transit-live/0.1 (student project)"


class FeedError(Exception):
    """Raised when an upstream feed can't be fetched or decoded."""


def _headers():
    headers = {"User-Agent": USER_AGENT}
    if settings.MTA_API_KEY:
        headers["x-api-key"] = settings.MTA_API_KEY
    return headers


def fetch_bytes(url, params=None):
    try:
        response = requests.get(url, headers=_headers(), params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise FeedError(f"GET {url} failed: {exc}") from exc
    return response.content


def fetch_json(url, params=None):
    try:
        response = requests.get(url, headers=_headers(), params=params, timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        raise FeedError(f"GET {url} failed: {exc}") from exc
    except ValueError as exc:
        raise FeedError(f"{url} did not return JSON") from exc


def fetch_gtfs_rt(url, params=None):
    """Download a GTFS-realtime protobuf feed and decode it into a FeedMessage."""
    feed = gtfs_realtime_pb2.FeedMessage()
    try:
        feed.ParseFromString(fetch_bytes(url, params=params))
    except FeedError:
        raise
    except Exception as exc:  # protobuf DecodeError and friends
        raise FeedError(f"{url} is not valid GTFS-realtime: {exc}") from exc
    return feed
