"""Platform admin call campaigns: campaigns, their contact lists, Google Places imports and voicemail drops.
Every route needs platform_admin except the voicemail audio link, which is signed so the phone provider can fetch it."""
from fastapi import Depends, Request
from fastapi.responses import FileResponse

from app.http.controllers.base import ApiError
from app.http.requests.call_campaigns import (
    CampaignIn,
    ContactsAddIn,
    ContactUpdateIn,
    MailContactsAddIn,
    PlacesKeyIn,
    PlacesSearchIn,
    RequeueIn,
)
from app.services.call_campaigns_service import call_campaigns_service
from app.services.campaign_dialer_service import campaign_dialer_service
from app.services.places_search_service import places_search_service
from app.utils.auth import platform_admin


class CallCampaignsController:
    def __init__(self, campaigns, dialer, places):
        self.campaigns = campaigns
        self.dialer = dialer
        self.places = places

    # ---------- campaigns ----------

    def list_campaigns(self, user=Depends(platform_admin)):
        return self.campaigns.list_campaigns()

    def create_campaign(self, body: CampaignIn, user=Depends(platform_admin)):
        return self.campaigns.create_campaign(body.model_dump(), user)

    def get_campaign(self, campaign_id: str, user=Depends(platform_admin)):
        return self.campaigns.get_campaign(campaign_id)

    def update_campaign(self, campaign_id: str, body: CampaignIn, user=Depends(platform_admin)):
        return self.campaigns.update_campaign(campaign_id, body.model_dump(), user)

    def delete_campaign(self, campaign_id: str, user=Depends(platform_admin)):
        if self.dialer.is_dialing(campaign_id):
            raise ApiError("This campaign is dialling right now. End its calls first.", 409)
        return self.campaigns.delete_campaign(campaign_id, user)

    # ---------- contacts ----------

    def list_contacts(self, campaign_id: str, status: str = "", q: str = "", page: int = 0,
                      user=Depends(platform_admin)):
        return self.campaigns.list_contacts(campaign_id, status=status, q=q, page=page)

    def add_contacts(self, campaign_id: str, body: ContactsAddIn, user=Depends(platform_admin)):
        rows = [row.model_dump() for row in body.rows] + self.campaigns.parse_pasted(body.text, body.market)
        source = body.source
        if body.csv.strip():
            rows += self.campaigns.parse_csv(body.csv, body.market)
            source = "import"
        if not rows:
            raise ApiError("Add at least one phone number", 422)
        return self.campaigns.add_contacts(campaign_id, rows, source, user)

    def add_mail_contacts(self, campaign_id: str, body: MailContactsAddIn, user=Depends(platform_admin)):
        rows = self.campaigns.mail_contact_rows(q=body.q, tag=body.tag, stage=body.stage, source=body.source)
        if not rows:
            raise ApiError("None of those email contacts has a phone number", 422)
        return self.campaigns.add_contacts(campaign_id, rows, "contacts", user)

    def update_contact(self, campaign_id: str, contact_id: str, body: ContactUpdateIn, user=Depends(platform_admin)):
        return self.campaigns.update_contact(campaign_id, contact_id, status=body.status, notes=body.notes)

    def remove_contact(self, campaign_id: str, contact_id: str, user=Depends(platform_admin)):
        return self.campaigns.remove_contact(campaign_id, contact_id)

    def requeue(self, campaign_id: str, body: RequeueIn, user=Depends(platform_admin)):
        return self.campaigns.requeue(campaign_id, body.statuses, user)

    def list_calls(self, campaign_id: str, user=Depends(platform_admin)):
        return self.campaigns.list_calls(campaign_id)

    # ---------- voicemail drops ----------

    def list_voicemails(self, user=Depends(platform_admin)):
        return self.campaigns.list_voicemails()

    async def upload_voicemail(self, request: Request, name: str = "", user=Depends(platform_admin)):
        return self.campaigns.upload_voicemail(await request.body(), name, user)

    def delete_voicemail(self, voicemail_id: str, user=Depends(platform_admin)):
        return self.campaigns.delete_voicemail(voicemail_id, user)

    def voicemail_audio(self, voicemail_id: str, exp: int = 0, sig: str = ""):
        path, media_type = self.campaigns.voicemail_file(voicemail_id, exp=exp, sig=sig)
        return FileResponse(path, media_type=media_type, headers={"Cache-Control": "private, max-age=3600"})

    # ---------- Google Places ----------

    def places_status(self, user=Depends(platform_admin)):
        return self.places.status()

    def save_places_key(self, body: PlacesKeyIn, user=Depends(platform_admin)):
        return self.places.save_key(body.api_key, user)

    def places_search(self, body: PlacesSearchIn, user=Depends(platform_admin)):
        return self.places.search(body.query, body.limit, body.market, user)


call_campaigns_controller = CallCampaignsController(call_campaigns_service, campaign_dialer_service, places_search_service)
