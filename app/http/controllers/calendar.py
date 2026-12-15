"""Calendar, bookings, Google Calendar, office hours, and iCal feed routes."""
from fastapi import Depends
from fastapi.responses import RedirectResponse, Response

from app.http.requests.calendar import CalendarIn, GoogleCalIn, GoogleOrderIn, HoursIn, TimeOffIn
from app.services import calendar_admin
from app.utils.auth import tenant_for_admin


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
