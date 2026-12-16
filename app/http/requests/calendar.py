"""Request schemas for calendar, bookings, Google Calendar, and office hours routes."""
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.brain.forwarding import parse_hours

_HM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$|^24:00$")
_MAX_RANGES = 6
_DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WeeklyMap = dict[Literal["0", "1", "2", "3", "4", "5", "6"], list[tuple[str, str]]]


def _hm(text: str) -> int:
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def _clean_weekly(weekly: dict) -> dict[str, list[tuple[str, str]]]:
    cleaned: dict[str, list[tuple[str, str]]] = {}
    for day_idx in range(7):
        day_key = str(day_idx)
        day_name = _DAY_NAMES[day_idx]
        ranges = sorted(weekly.get(day_key) or [])

        if len(ranges) > _MAX_RANGES:
            raise ValueError(f"Up to {_MAX_RANGES} time ranges per day")

        for start, end in ranges:
            if not (_HM_RE.match(start) and _HM_RE.match(end)) or _hm(start) >= _hm(end):
                raise ValueError(f"{day_name}: each range must end after it starts")

        for (_, prev_end), (next_start, _) in zip(ranges, ranges[1:]):
            if _hm(next_start) < _hm(prev_end):
                raise ValueError(f"{day_name}: two time ranges overlap")

        cleaned[day_key] = [(start, end) for start, end in ranges]
    return cleaned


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
    weekly: WeeklyMap | None = None
    use_office_hours: bool | None = None
    calendar_mode: Literal["order", "all"] | None = None

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @field_validator("hours")
    @classmethod
    def _validate_hours(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if cleaned and not parse_hours(cleaned):
            raise ValueError("Couldn't read those hours. Try a format like: Mon-Fri 8am-5pm, Sat 9am-12pm")
        return cleaned

    @field_validator("busy_ics_url")
    @classmethod
    def _validate_busy_ics_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        url = value.strip()
        if url.startswith("webcal://"):
            url = "https://" + url[len("webcal://"):]
        if url and not url.startswith(("https://", "http://")):
            raise ValueError("Paste the full calendar address, starting with https://")
        return url

    @field_validator("weekly")
    @classmethod
    def _validate_weekly(cls, value: WeeklyMap | None) -> dict[str, list[tuple[str, str]]] | None:
        if value is None:
            return None
        return _clean_weekly(value)


class GoogleCalIn(BaseModel):
    enabled: bool | None = None
    label: str | None = Field(None, max_length=60)

    @field_validator("label")
    @classmethod
    def _clean_label(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class GoogleOrderIn(BaseModel):
    ids: list[str] = Field(..., max_length=50)


class TimeOffIn(BaseModel):
    date: date
    end_date: date | None = None
    all_day: bool = True
    start: str | None = None
    end: str | None = None
    note: str = Field("", max_length=80)

    @field_validator("note")
    @classmethod
    def _clean_note(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def _validate_range_and_times(self) -> "TimeOffIn":
        effective_end = self.end_date or self.date
        if effective_end < self.date:
            raise ValueError("The last day can't be before the first day")
        if (effective_end - self.date).days > 366:
            raise ValueError("Time off can be up to a year at a time")
        if not self.all_day:
            valid_times = bool(
                self.start
                and self.end
                and _HM_RE.match(self.start)
                and _HM_RE.match(self.end)
                and _hm(self.start) < _hm(self.end)
            )
            if not valid_times:
                raise ValueError("Choose a start and end time, with the end after the start")
        return self


class HoursIn(BaseModel):
    weekly: WeeklyMap
    use_for_bookings: bool = True

    @field_validator("weekly")
    @classmethod
    def _validate_weekly(cls, value: WeeklyMap) -> dict[str, list[tuple[str, str]]]:
        return _clean_weekly(value)
