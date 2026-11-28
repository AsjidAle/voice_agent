"""The business's phone number and how its calls are handled (Twilio, optional). Owner only (ROLE_RULES in
app/auth.py). The Twilio account itself is the platform admin's (app/api/platform.py, Phone calls)."""
import re

from fastapi import Depends, HTTPException
from pydantic import BaseModel, Field

from .base import ApiRouter
from .. import db, handover
from ..auth import tenant_for_admin
from ..brain import forwarding
from ..voice import twilio

router = ApiRouter()

E164 = re.compile(r"^\+[1-9]\d{7,14}$")


class FlowIn(BaseModel):
    ring_numbers: list[str] = Field(default_factory=list, max_length=5)
    ring_mode: str = "in_turn"
    ring_seconds: int = Field(20, ge=5, le=60)
    rounds: int = Field(2, ge=1, le=3)
    screening: bool = True
    fallback: str = "ai_callback"
    callback_within_minutes: int = Field(60, ge=15, le=480)
    callback_promise: str = Field("", max_length=120)
    missed_calls: bool = False
    business_number: str = Field("", max_length=30)
    missed_greeting: str = Field("", max_length=400)


class TelephonyIn(BaseModel):
    phone_number: str | None = None
    enabled: bool | None = None
    flow: FlowIn | None = None


def view(tenant):
    s = twilio.settings(tenant)
    f = twilio.flow(tenant)
    return {"configured": twilio.configured(), "enabled": s["enabled"], "phone_number": s["phone_number"],
            "provider": "twilio", "webhook_url": twilio.public_url("/api/twilio/voice"),
            "status_callback_url": twilio.public_url("/api/twilio/status"),
            "feature": handover.has_feature(tenant, "phone_number"), "flow": f,
            "connected": bool((tenant.get("telephony") or {}).get("webhooks_set")),
            "callback_example": forwarding.callback_promise(tenant, None, f),
            "team_numbers": team_numbers(tenant)}


def team_numbers(tenant):
    """The numbers on the Call forwarding page (on-call, office, sales), for the ring plan's "after that, ring"."""
    nums = ((tenant.get("forwarding") or {}).get("numbers") or {})
    return {k: v for k, v in nums.items() if v}


def _clean_number(raw, region, what):
    n = re.sub(r"[\s()-]", "", raw or "")
    if not n:
        return ""
    d = handover.dial_number(n, region)
    if not d:
        raise HTTPException(422, f"{what}: enter a full phone number, e.g. +441234567890")
    return d


def loop_check(tenant, flow, phone_number):
    """Never let the assistant ring a number that sends its calls straight back to the assistant."""
    region = tenant.get("region") or "uk"
    targets = {handover.dial_number(n, region) for n in flow["ring_numbers"]}
    targets |= {handover.dial_number(n, region) for n in team_numbers(tenant).values()}
    targets.discard(None)
    if phone_number and phone_number in targets:
        raise HTTPException(422, "Your team numbers can't include the assistant's own number: the call would ring the "
                                 "assistant again.")
    if flow["missed_calls"] and flow["business_number"] and flow["business_number"] in targets:
        raise HTTPException(422, "Your main number forwards missed calls to the assistant, so the assistant can't ring "
                                 "it when someone asks for a person: the call would come straight back. Use a direct "
                                 "mobile or extension for your team instead.")


@router.get("/api/admin/telephony")
def get_telephony(tenant=Depends(tenant_for_admin)):
    return view(tenant)


@router.put("/api/admin/telephony")
def put_telephony(body: TelephonyIn, tenant=Depends(tenant_for_admin)):
    update = {"telephony.provider": "twilio"}
    region = tenant.get("region") or "uk"
    number = (tenant.get("telephony") or {}).get("phone_number")
    if body.phone_number is not None:
        number = re.sub(r"[\s()-]", "", body.phone_number)
        if number and not E164.match(number):
            raise HTTPException(422, "Enter the number in international format, e.g. +441234567890")
        if number and db.tenants.find_one({"telephony.phone_number": number, "_id": {"$ne": tenant["_id"]}}, {"_id": 1}):
            raise HTTPException(409, "That number is already connected to another business.")
        update["telephony.phone_number"] = number or None
    if body.enabled is not None:
        if body.enabled and not handover.has_feature(tenant, "phone_number"):
            raise HTTPException(402, "Phone numbers aren't included in your plan.")
        update["telephony.enabled"] = body.enabled
    if body.flow is not None:
        f = body.flow.model_dump()
        if f["ring_mode"] not in ("in_turn", "all_at_once"):
            raise HTTPException(422, "Choose to ring your team one at a time or all together")
        if f["fallback"] not in ("ai_callback", "voicemail"):
            raise HTTPException(422, "Choose what happens when nobody answers")
        f["ring_numbers"] = [n for n in (_clean_number(x, region, "Team number") for x in f["ring_numbers"]) if n]
        f["business_number"] = _clean_number(f["business_number"], region, "Your main number")
        if f["missed_calls"] and not f["business_number"]:
            raise HTTPException(422, "Add the main number your customers call, so we know which calls are missed calls")
        f["callback_promise"] = re.sub(r"\s+", " ", f["callback_promise"]).strip().rstrip(".")
        f["missed_greeting"] = re.sub(r"\s+", " ", f["missed_greeting"]).strip()
        loop_check(tenant, f, number)
        update["telephony.flow"] = f
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": update})
    fresh = db.tenants.find_one({"_id": tenant["_id"]})
    if body.phone_number and twilio.configured():   # point the number at us in Twilio, so nothing has to be pasted
        ok = twilio.connect_number(fresh)
        db.tenants.update_one({"_id": tenant["_id"]}, {"$set": {"telephony.webhooks_set": bool(ok)}})
        fresh = db.tenants.find_one({"_id": tenant["_id"]})
    return view(fresh)
