"""IndexNow key-file route."""
from app.services import indexnow as indexnow_service
from app.services.indexnow import ENDPOINT, KEY, submit, submit_in_background  # noqa: F401


def key_file():
    return indexnow_service.KEY
