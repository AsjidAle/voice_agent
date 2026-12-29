"""Find businesses to call with the Google Places API (Text Search), for the platform admin's call campaigns.

This uses Google's official API rather than scraping Google's pages, which their terms forbid and which breaks
without warning. Asking for phone numbers and websites puts each request in Google's higher-priced Places tier,
which is why the admin chooses how many results to fetch.
"""
import base64
import hashlib

import httpx

from app.http.controllers.base import ApiError
from app.models import db
from app.services.call_campaigns_service import to_e164
from app.utils import config, security
from app.utils.common import audit

SEARCH_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join([
    "places.id", "places.displayName", "places.formattedAddress", "places.internationalPhoneNumber",
    "places.websiteUri", "places.primaryTypeDisplayName", "places.rating", "places.userRatingCount",
    "places.businessStatus", "places.googleMapsUri", "nextPageToken",
])
PAGE_SIZE = 20
MAX_RESULTS = 60     # Text Search returns at most three pages of 20
_SETTINGS_ID = "google_places"


class PlacesSearchService:
    """The saved Places API key and business searches that turn into campaign contacts."""

    @staticmethod
    def _fernet():
        from cryptography.fernet import Fernet

        return Fernet(base64.urlsafe_b64encode(hashlib.sha256(security._master() + b"|places").digest()))

    def api_key(self):
        doc = db.platform_settings.find_one({"_id": _SETTINGS_ID}) or {}
        sealed = doc.get("api_key_sealed")
        if sealed:
            try:
                return self._fernet().decrypt(sealed.encode()).decode()
            except Exception:  # noqa: BLE001 - a key sealed under an old SESSION_SECRET: fall back to .env
                pass
        return config.GOOGLE_PLACES_API_KEY

    def status(self):
        doc = db.platform_settings.find_one({"_id": _SETTINGS_ID}) or {}
        return {"configured": bool(self.api_key()), "saved": bool(doc.get("api_key_sealed")),
                "from_env": bool(config.GOOGLE_PLACES_API_KEY) and not doc.get("api_key_sealed")}

    def save_key(self, api_key, user):
        key = (api_key or "").strip()
        if key:
            sealed = self._fernet().encrypt(key.encode()).decode()
            db.platform_settings.update_one({"_id": _SETTINGS_ID}, {"$set": {"api_key_sealed": sealed}}, upsert=True)
        else:
            db.platform_settings.update_one({"_id": _SETTINGS_ID}, {"$unset": {"api_key_sealed": ""}})
        audit(user, "campaign.places_key", _SETTINGS_ID, {"saved": bool(key)})
        return self.status()

    @staticmethod
    def _result(place, market):
        phone = to_e164(place.get("internationalPhoneNumber"), market)
        return {
            "place_id": place.get("id") or "",
            "business": ((place.get("displayName") or {}).get("text") or "")[:160],
            "address": (place.get("formattedAddress") or "")[:240],
            "phone": phone,
            "website": (place.get("websiteUri") or "")[:240],
            "category": ((place.get("primaryTypeDisplayName") or {}).get("text") or "")[:80],
            "rating": place.get("rating"),
            "reviews": place.get("userRatingCount") or 0,
            "maps_url": (place.get("googleMapsUri") or "")[:300],
        }

    def _page(self, key, body):
        try:
            with httpx.Client(timeout=15) as client:
                res = client.post(SEARCH_URL, json=body, headers={
                    "X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELD_MASK, "Content-Type": "application/json"})
        except httpx.HTTPError as exc:
            raise ApiError(f"Couldn't reach Google Places ({type(exc).__name__})", 502) from exc
        try:
            data = res.json()
        except ValueError:
            data = {}
        if res.status_code >= 400:
            message = ((data.get("error") or {}).get("message") or "").strip()[:200]
            raise ApiError(f"Google Places said no (HTTP {res.status_code}){': ' + message if message else ''}", 502)
        return data

    def search(self, query, limit, market, user):
        key = self.api_key()
        if not key:
            raise ApiError("Add a Google Places API key first", 409)
        limit = max(1, min(int(limit or PAGE_SIZE), MAX_RESULTS))
        region = "GB" if market == "UK" else "US"
        results, token = [], None
        while len(results) < limit:
            body = {"textQuery": query, "pageSize": PAGE_SIZE, "regionCode": region}
            if token:
                body["pageToken"] = token
            data = self._page(key, body)
            for place in data.get("places") or []:
                if place.get("businessStatus") not in (None, "", "OPERATIONAL"):
                    continue   # closed for good or for now: nobody to call
                results.append(self._result(place, market))
            token = data.get("nextPageToken")
            if not token:
                break
        results = results[:limit]
        audit(user, "campaign.places_search", query[:120], {"results": len(results)})
        return {"results": results, "with_phone": sum(1 for r in results if r["phone"])}


places_search_service = PlacesSearchService()
