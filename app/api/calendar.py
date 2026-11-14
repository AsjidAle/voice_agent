"""Calendar & bookings: owner settings, booking list, and the private iCal feed calendar apps subscribe to."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import booking, db
from ..auth import tenant_for_admin
from ..brain.bank import profile_fields
from ..brain.forwarding import parse_hours

router = APIRouter()


class CalendarIn(BaseModel):
    enabled: bool | None = None
    title: str | None = Field(None, max_length=60)
    slot_minutes: Literal[30, 45, 60, 90, 120] | None = None
    buffer_minutes: int | None = Field(None, ge=0, le=240)
    notice_hours: int | None = Field(None, ge=0, le=168)
    days_ahead: int | None = Field(None, ge=1, le=60)
    max_per_day: int | None = Field(None, ge=1, le=20)
    hours: str | None = Field(None, max_length=200)
    busy_ics_url: str | None = Field(None, max_length=1000)


def _view(tenant):
    s = booking.settings(tenant)
    fields = profile_fields(tenant["_id"])
    slots = booking.free_slots(tenant, fields, n=6) if s["enabled"] else []
    return {**{k: v for k, v in s.items() if k != "feed_token"},
            "feed_url": booking.feed_url(tenant),
            "hours_used": s["hours"] or fields.get("office_hours") or "Mon-Fri 8am-5pm",
            "next_slots": [booking.label(tenant, t) for t in slots]}


@router.get("/api/admin/calendar")
def get_calendar(tenant=Depends(tenant_for_admin)):
    return _view(tenant)


@router.put("/api/admin/calendar")
def put_calendar(body: CalendarIn, tenant=Depends(tenant_for_admin)):
    changes = body.model_dump(exclude_none=True)
    if "hours" in changes:
        changes["hours"] = changes["hours"].strip() or None
        if changes["hours"] and not parse_hours(changes["hours"]):
            raise HTTPException(422, "Couldn't read those hours. Try a format like: Mon-Fri 8am-5pm, Sat 9am-12pm")
    if "busy_ics_url" in changes:
        url = changes["busy_ics_url"].strip()
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        if url and not url.startswith(("https://", "http://")):
            raise HTTPException(422, "Paste the full calendar address, starting with https://")
        changes["busy_ics_url"] = url or None
    if changes:
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {f"calendar.{k}": v for k, v in changes.items()}})
    return _view(db.tenants.find_one({"_id": tenant["_id"]}))


@router.post("/api/admin/calendar/check")
def check_busy_calendar(tenant=Depends(tenant_for_admin)):
    """Read the owner's calendar now and say how many busy times we can see."""
    url = booking.settings(tenant)["busy_ics_url"]
    if not url:
        raise HTTPException(422, "Add your calendar's secret iCal address first")
    booking._ics_cache.pop(url, None)
    events = booking.busy_from_ics(url)
    upcoming = [e for e in events if e[1] > db.now()]
    return {"events": len(events), "upcoming": len(upcoming),
            "message": f"Connected: {len(upcoming)} upcoming busy times found." if events else
            "We couldn't read any events. Check it's the secret iCal address (it ends in .ics)."}


@router.get("/api/admin/bookings")
def list_bookings(tenant=Depends(tenant_for_admin), include_past: bool = False):
    q = {"tenant_id": tenant["_id"]}
    if not include_past:
        q["end"] = {"$gt": db.now()}
    items = list(db.bookings.find(q).sort("start", 1).limit(200))
    return {"bookings": [{**b, "when": booking.label(tenant, b["start"]), "start": b["start"].isoformat(),
                          "end": b["end"].isoformat(), "created_at": b["created_at"].isoformat(),
                          "google_link": booking.google_link(tenant, b)} for b in items]}


@router.post("/api/admin/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str, tenant=Depends(tenant_for_admin)):
    if not booking.cancel(tenant["_id"], booking_id):
        raise HTTPException(404, "Booking not found or already cancelled")
    return {"ok": True}


@router.get("/api/calendar/{tenant_id}/{token}.ics", include_in_schema=False)
def ics_feed(tenant_id: str, token: str):
    tenant = db.tenants.find_one({"_id": tenant_id})
    if not tenant or not token or (tenant.get("calendar") or {}).get("feed_token") != token:
        raise HTTPException(404, "Not found")
    return Response(booking.ics_feed(tenant), media_type="text/calendar; charset=utf-8",
                    headers={"Cache-Control": "private, max-age=300"})
