"""Firebase Authentication for API requests.

The frontend signs users in with the Firebase JS SDK, then sends the user's ID token:
    Authorization: Bearer <firebase-id-token>
We verify it with firebase-admin and map the Firebase UID to a UserProfile.

Local development without Firebase: when DEBUG=True and no Firebase credentials are set,
a token of the form "dev:<any-user-id>" is accepted so you can test favorites with curl.
"""
import functools
import json

from django.conf import settings
from django.http import JsonResponse

from transit.models import UserProfile

_firebase_app = None


class AuthError(Exception):
    pass


def _verify_with_firebase(token):
    global _firebase_app
    import firebase_admin
    from firebase_admin import auth, credentials

    if _firebase_app is None:
        source = (
            json.loads(settings.FIREBASE_CREDENTIALS_JSON)
            if settings.FIREBASE_CREDENTIALS_JSON
            else settings.FIREBASE_CREDENTIALS_FILE
        )
        _firebase_app = firebase_admin.initialize_app(credentials.Certificate(source))
    try:
        decoded = auth.verify_id_token(token)
    except Exception as exc:
        raise AuthError("Invalid or expired token") from exc
    return decoded["uid"], decoded.get("email", "")


def firebase_configured():
    return bool(settings.FIREBASE_CREDENTIALS_FILE or getattr(settings, "FIREBASE_CREDENTIALS_JSON", ""))


def verify_token(token):
    if firebase_configured():
        return _verify_with_firebase(token)
    if settings.DEBUG and token.startswith("dev:") and len(token) > 4:
        return token[4:], ""
    raise AuthError("Firebase is not configured on the server")


def firebase_user_required(view):
    @functools.wraps(view)
    def wrapper(request, *args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return JsonResponse({"error": "Missing Authorization: Bearer <token>"}, status=401)
        try:
            uid, email = verify_token(header[len("Bearer "):].strip())
        except AuthError as exc:
            return JsonResponse({"error": str(exc)}, status=401)
        profile, created = UserProfile.objects.get_or_create(firebase_uid=uid, defaults={"email": email})
        if not created and email and profile.email != email:
            profile.email = email
            profile.save(update_fields=["email"])
        request.profile = profile
        return view(request, *args, **kwargs)

    return wrapper
