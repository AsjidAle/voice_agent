"""Platform admin parallel dialer for call campaigns, and the provider webhooks for each dialled line.
The webhook routes check the provider's signature and the line's signed link instead of a login."""
from fastapi import Depends, Request

from app.http.requests.call_campaigns import DialIn
from app.services.campaign_dialer_service import campaign_dialer_service
from app.utils.auth import platform_admin


class CampaignDialerController:
    def __init__(self, dialer):
        self.dialer = dialer

    def session(self, campaign_id: str, user=Depends(platform_admin)):
        return self.dialer.session(campaign_id)

    def dial(self, campaign_id: str, body: DialIn, user=Depends(platform_admin)):
        return self.dialer.dial(campaign_id, body.lines, body.contact_ids, user)

    def drop_voicemail(self, campaign_id: str, line_id: str, user=Depends(platform_admin)):
        return self.dialer.drop_voicemail(campaign_id, line_id, user)

    def drop_all_voicemails(self, campaign_id: str, user=Depends(platform_admin)):
        return self.dialer.drop_all_voicemails(campaign_id, user)

    def hangup_line(self, campaign_id: str, line_id: str, user=Depends(platform_admin)):
        return self.dialer.hangup_line(campaign_id, line_id, user)

    def end_batch(self, campaign_id: str, user=Depends(platform_admin)):
        return self.dialer.end_batch(campaign_id, user)

    async def line_answer(self, request: Request):
        return await self.dialer.handle_answer(request)

    async def line_status(self, request: Request):
        return await self.dialer.handle_status(request)


campaign_dialer_controller = CampaignDialerController(campaign_dialer_service)
