"""Calendar, bookings, Google Calendar, office hours, and iCal feed routes."""
from datetime import date
from typing import Literal

from fastapi import Depends
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, Field

from app.services import calendar_admin
from app.utils.auth import tenant_for_admin


# ---------- request models ----------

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
    weekly: dict[Literal["0", "1", "2", "3", "4", "5", "6"], list[tuple[str, str]]] | None = None
    use_office_hours: bool | None = None
    calendar_mode: Literal["order", "all"] | None = None


class GoogleCalIn(BaseModel):
    enabled: bool | None = None
    label: str | None = Field(None, max_length=60)


class GoogleOrderIn(BaseModel):
    ids: list[str] = Field(..., max_length=50)


class TimeOffIn(BaseModel):
    date: date
    end_date: date | None = None
    all_day: bool = True
    start: str | None = None
    end: str | None = None
    note: str = Field("", max_length=80)


class HoursIn(BaseModel):
    weekly: dict[Literal["0", "1", "2", "3", "4", "5", "6"], list[tuple[str, str]]]
    use_for_bookings: bool = True


# ---------- calendar settings & time off ----------

def get_calendar(tenant=Depends(tenant_for_admin)):
    return calendar_admin.calendar_view(tenant)


def put_calendar(body: CalendarIn, tenant=Depends(tenant_for_admin)):
    return calendar_admin.update_calendar(tenant, body.model_dump(exclude_none=True))


def add_time_off(body: TimeOffIn, tenant=Depends(tenant_for_admin)):
    return calendar_admin.add_time_off(
        tenant,
        body.date,
        body.end_date,
        body.all_day,
        body.start,
        body.end,
        body.note,
    )


def delete_time_off(entry_id: str, tenant=Depends(tenant_for_admin)):
    return calendar_admin.delete_time_off(tenant, entry_id)


def get_agenda(days: int = 14, tenant=Depends(tenant_for_admin)):
    return calendar_admin.get_agenda(tenant, days=days)


def check_busy_calendar(tenant=Depends(tenant_for_admin)):
    return calendar_admin.check_busy_calendar(tenant)


# ---------- bookings ----------

def list_bookings(tenant=Depends(tenant_for_admin), include_past: bool = False):
    return calendar_admin.list_bookings(tenant, include_past=include_past)


def cancel_booking(booking_id: str, tenant=Depends(tenant_for_admin)):
    return calendar_admin.cancel_booking(tenant, booking_id)


# ---------- Google Calendar ----------

def google_calendar_connect(tenant=Depends(tenant_for_admin)):
    return calendar_admin.google_connect_url(tenant)


def google_calendar_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    redirect_url = calendar_admin.google_callback_redirect(code=code, state=state, error=error)
    return RedirectResponse(redirect_url, status_code=302)


def google_calendar_update(conn_id: str, body: GoogleCalIn, tenant=Depends(tenant_for_admin)):
    return calendar_admin.google_update(tenant, conn_id, enabled=body.enabled, label=body.label)


def google_calendar_order(body: GoogleOrderIn, tenant=Depends(tenant_for_admin)):
    return calendar_admin.google_reorder(tenant, body.ids)


def google_calendar_disconnect(conn_id: str, tenant=Depends(tenant_for_admin)):
    return calendar_admin.google_disconnect(tenant, conn_id)


def google_calendar_test(conn_id: str, tenant=Depends(tenant_for_admin)):
    return calendar_admin.google_test(tenant, conn_id)


# ---------- iCal feed & office hours ----------

def ics_feed(tenant_id: str, token: str):
    feed = calendar_admin.ics_feed_text(tenant_id, token)
    return Response(
        feed,
        media_type="text/calendar; charset=utf-8",
        headers={"Cache-Control": "private, max-age=300"},
    )


def get_hours(tenant=Depends(tenant_for_admin)):
    return calendar_admin.hours_view(tenant)


def put_hours(body: HoursIn, tenant=Depends(tenant_for_admin)):
    return calendar_admin.update_hours(tenant, body.weekly, use_for_bookings=body.use_for_bookings)
