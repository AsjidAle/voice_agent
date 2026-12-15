"""The business's phone number and how its calls are handled (owner-only via ROLE_RULES)."""
from fastapi import Depends

from app.http.requests.telephony import FlowIn, TelephonyIn
from app.services import phone_admin
from app.utils.auth import tenant_for_admin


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
