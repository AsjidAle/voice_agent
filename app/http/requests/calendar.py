"""Request schemas for calendar, bookings, Google Calendar, and office hours routes."""
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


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
