"""The business's phone number (Twilio, optional). Owner only (ROLE_RULES in app/auth.py)."""
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .. import db, handover
from ..auth import tenant_for_admin
from ..voice import twilio

router = APIRouter()

E164 = re.compile(r"^\+[1-9]\d{7,14}$")


class TelephonyIn(BaseModel):
    phone_number: str | None = None
    enabled: bool | None = None


def view(tenant):
    s = twilio.settings(tenant)
    return {"configured": twilio.configured(), "enabled": s["enabled"], "phone_number": s["phone_number"],
            "provider": "twilio", "webhook_url": twilio.public_url("/api/twilio/voice"),
            "status_callback_url": twilio.public_url("/api/twilio/status"),
            "feature": handover.has_feature(tenant, "phone_number")}


@router.get("/api/admin/telephony")
def get_telephony(tenant=Depends(tenant_for_admin)):
    return view(tenant)


@router.put("/api/admin/telephony")
def put_telephony(body: TelephonyIn, tenant=Depends(tenant_for_admin)):
    update = {"telephony.provider": "twilio"}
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
    db.tenants.update_one({"_id": tenant["_id"]}, {"$set": update})
    return view(db.tenants.find_one({"_id": tenant["_id"]}))
