"""Web Push (VAPID) helpers.

On first use a VAPID key pair is generated and stored in ``data/vapid_private.pem``.
The public key (base64url, uncompressed point) is exposed to the frontend so
the browser can create a push subscription. ``send_to_all`` delivers a JSON
payload to every stored subscription and removes the ones that expired.
"""

import base64
import json
import logging
from functools import lru_cache

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid01
from pywebpush import WebPushException, webpush
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import PushSubscription

log = logging.getLogger(__name__)


@lru_cache
def _vapid() -> Vapid01:
    """Load the VAPID key pair from disk, creating it on first run."""
    path = get_settings().data_dir / "vapid_private.pem"
    if path.exists():
        return Vapid01.from_file(str(path))
    v = Vapid01()
    v.generate_keys()
    v.save_key(str(path))
    log.info("Generated new VAPID key pair at %s", path)
    return v


def public_key_b64() -> str:
    """Return the VAPID public key in the base64url format browsers expect."""
    raw = _vapid().public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def send_to_all(db: Session, title: str, body: str, url: str = "/", tag: str = "") -> int:
    """Send a notification to every subscribed device.

    Args:
        db: Database session.
        title: Notification title.
        body: Notification body text.
        url: App path opened when the user clicks the notification.
        tag: Optional tag so repeated notifications replace each other.

    Returns:
        Number of devices the notification was delivered to.
    """
    payload = json.dumps({"title": title, "body": body, "url": url, "tag": tag})
    settings = get_settings()
    delivered = 0
    for sub in db.scalars(select(PushSubscription)).all():
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                },
                data=payload,
                vapid_private_key=_vapid(),
                vapid_claims={"sub": settings.vapid_subject},
                ttl=3600,
            )
            delivered += 1
        except WebPushException as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status in (404, 410):
                log.info("Removing expired push subscription %s", sub.id)
                db.delete(sub)
            else:
                log.warning("Push to subscription %s failed: %s", sub.id, exc)
        except Exception:  # network errors etc. must not kill the reminder loop
            log.exception("Unexpected error sending push to subscription %s", sub.id)
    db.commit()
    return delivered
