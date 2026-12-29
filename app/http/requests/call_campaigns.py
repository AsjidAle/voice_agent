"""Request schemas for the platform admin's call campaigns (/api/platform/campaigns/*)."""
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.http.requests import require_non_blank
from app.http.requests.platform import _clean_e164
from app.services.call_campaigns_service import MAX_CONTACTS_PER_ADD, STATUSES
from app.services.campaign_dialer_service import MAX_LINES

Market = Literal["US", "UK"]


class CampaignIn(BaseModel):
    name: str = Field(..., max_length=120)
    from_number: str = Field(..., max_length=24)
    provider: Literal["", "twilio", "signalwire"] = ""
    lines: int = Field(3, ge=1, le=MAX_LINES)
    ring_seconds: int = Field(25, ge=10, le=60)
    voicemail_id: str = Field("", max_length=40)
    auto_voicemail: bool = False
    abandon_message: str = Field("", max_length=300)
    notes: str = Field("", max_length=2000)

    @field_validator("name")
    @classmethod
    def _require_name(cls, value: str) -> str:
        return require_non_blank(value, "Give the campaign a name")

    @field_validator("from_number")
    @classmethod
    def _validate_from_number(cls, value: str) -> str:
        return _clean_e164(value, "From number")

    @field_validator("abandon_message", "notes")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class ContactRowIn(BaseModel):
    phone: str = Field(..., max_length=40)
    name: str = Field("", max_length=120)
    business: str = Field("", max_length=160)
    email: str = Field("", max_length=160)
    city: str = Field("", max_length=80)
    address: str = Field("", max_length=240)
    website: str = Field("", max_length=300)
    maps_url: str = Field("", max_length=300)
    place_id: str = Field("", max_length=200)
    category: str = Field("", max_length=80)
    rating: float | None = Field(None, ge=0, le=5)
    reviews: int = Field(0, ge=0)
    context: str = Field("", max_length=2000)
    market: Market = "US"


class ContactsAddIn(BaseModel):
    """Typed or pasted text (one number per line), rows (such as chosen Google Places results), or the text of a
    CSV file (such as the Lead Finder extension's export)."""
    text: str = Field("", max_length=200_000)
    csv: str = Field("", max_length=5_000_000)
    rows: list[ContactRowIn] = Field(default_factory=list, max_length=MAX_CONTACTS_PER_ADD)
    source: Literal["manual", "google", "import"] = "manual"
    market: Market = "US"


class MailContactsAddIn(BaseModel):
    q: str = Field("", max_length=80)
    tag: str = Field("", max_length=30)
    stage: str = Field("", max_length=30)
    source: str = Field("", max_length=40)


class ContactUpdateIn(BaseModel):
    status: str | None = Field(None, max_length=30)
    notes: str | None = Field(None, max_length=2000)

    @field_validator("status")
    @classmethod
    def _known_status(cls, value: str | None) -> str | None:
        if value is not None and value not in STATUSES:
            raise ValueError("Unknown contact status")
        return value


class RequeueIn(BaseModel):
    statuses: list[str] = Field(default_factory=list, max_length=20)


class DialIn(BaseModel):
    lines: int = Field(0, ge=0, le=MAX_LINES)   # 0 = the campaign's own setting
    contact_ids: list[str] = Field(default_factory=list, max_length=MAX_LINES)


class PlacesSearchIn(BaseModel):
    query: str = Field(..., min_length=2, max_length=200)
    limit: int = Field(20, ge=1, le=60)
    market: Market = "US"

    @field_validator("query")
    @classmethod
    def _require_query(cls, value: str) -> str:
        return require_non_blank(value, "Type what to search for, e.g. roofers in Dallas TX")


class PlacesKeyIn(BaseModel):
    api_key: str = Field("", max_length=200)
