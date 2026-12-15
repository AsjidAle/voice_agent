"""The business's phone number and how its calls are handled (owner-only via ROLE_RULES)."""
from fastapi import Depends
from pydantic import BaseModel, Field

from app.services import phone_admin
from app.utils.auth import tenant_for_admin


# ---------- request models ----------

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
    enabled: bool | None = None
    flow: FlowIn | None = None


# ---------- compatibility aliases ----------

view = phone_admin.tenant_telephony_view
team_numbers = phone_admin.tenant_team_numbers
loop_check = phone_admin.check_forwarding_loop


# ---------- routes ----------

def get_telephony(tenant=Depends(tenant_for_admin)):
    return phone_admin.tenant_telephony_view(tenant)


def put_telephony(body: TelephonyIn, tenant=Depends(tenant_for_admin)):
    flow_data = body.flow.model_dump() if body.flow is not None else None
    return phone_admin.update_tenant_telephony(tenant, enabled=body.enabled, flow_data=flow_data)
