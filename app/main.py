"""FastAPI application entrypoint."""
from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.http.controllers import base, branding, voice
from app.http.middlewares.asgi import ( BodyLimit, HeadAsGet, RequestLog, SecurityHeaders, WidgetCORS, WidgetHostOnly )
from app.models import db
from app.routes import api, web
from app.services import accounts, billing, careers, demo, mailer, notify, org_deletion, own_site, tenants
from app.services.billing import referrals
from app.services.call_campaigns_service import call_campaigns_service
from app.utils import config, site_snapshot


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.ensure_indexes()
    accounts.ensure_indexes()
    tenants.enforce_voice_strict_mode()
    careers.ensure_indexes()
    call_campaigns_service.ensure_indexes()
    billing.setup()
    accounts.bootstrap_platform_admin()
    branding.restore_media()

    if os.environ.get("DEMO_ENABLED", "1") == "1":
        demo.ensure_in_background()
    else:
        try:
            site_snapshot.refresh()
        except Exception:
            pass

    own_site.ensure_in_background()
    voice.start_warm()
    voice.start_private_sweeper()
    notify.start()
    mailer.start()
    org_deletion.start()
    referrals.start()
    try:
        yield
    finally:
        referrals.stop()
        org_deletion.stop()
        mailer.stop()
        notify.stop()


app = FastAPI(title=config.BRAND_NAME, lifespan=lifespan)
base.install(app)

app.include_router(api.router)
app.include_router(web.router)

branding.MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(branding.MEDIA_DIR)), name="media")
app.mount("/app", StaticFiles(directory=str(config.STATIC_DIR / "admin")), name="admin-static")
app.mount("/platform", StaticFiles(directory=str(config.STATIC_DIR / "platform"), html=True), name="platform-static")
app.mount("/demo", StaticFiles(directory=str(config.STATIC_DIR / "demo"), html=True), name="demo-static")
app.mount("/site", StaticFiles(directory=str(config.STATIC_DIR / "site")), name="site-static")

# Pure ASGI middleware stack (outermost runs first)
app.add_middleware(RequestLog)
app.add_middleware(HeadAsGet)
app.add_middleware(SecurityHeaders)
app.add_middleware(WidgetHostOnly)
app.add_middleware(WidgetCORS)
app.add_middleware(BodyLimit)
