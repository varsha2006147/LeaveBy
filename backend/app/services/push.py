"""Web Push: sending a notification to a phone or browser, even when LeaveBy is closed.

How it works:
1. The browser subscribes with our VAPID *public* key and gets back an endpoint URL
   (on Google's/Mozilla's/Apple's push service) plus two encryption keys.
2. We store those (PushSubscription).
3. To notify, we encrypt the payload with the browser's keys, sign the request with our
   VAPID *private* key, and POST it to the endpoint. The push service wakes the phone,
   and our service worker (frontend/public/sw.js) shows the notification.

A sender is any function (subscription, payload) -> bool. Tests pass a fake one;
production uses `webpush_sender`. Returning False means "this subscription is dead"
(the user uninstalled or revoked permission), so we delete it.
"""
import json
import logging
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import PushSubscription

log = logging.getLogger(__name__)

Sender = Callable[[PushSubscription, dict], bool]


class PushNotConfigured(Exception):
    pass


def webpush_sender(sub: PushSubscription, payload: dict) -> bool:
    from pywebpush import WebPushException, webpush  # imported lazily: only the worker needs it

    if not settings.vapid_private_key:
        raise PushNotConfigured("VAPID keys are not set. Run: python -m app.scripts.make_vapid_keys")
    try:
        webpush(
            subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
            data=json.dumps(payload),
            vapid_private_key=settings.vapid_private_key,
            vapid_claims={"sub": settings.vapid_subject},
            ttl=30 * 60,  # a morning alert that arrives an hour late is useless
            headers={"Urgency": "high"},
        )
        return True
    except WebPushException as e:
        status = getattr(e.response, "status_code", None)
        if status in (404, 410):  # gone: unsubscribed or expired
            return False
        raise


def send_to_user(db: Session, user_id: int, payload: dict, sender: Sender) -> int:
    """Send to every device the user enabled. Returns how many got it."""
    sent = 0
    for sub in db.scalars(select(PushSubscription).where(PushSubscription.user_id == user_id)).all():
        try:
            if sender(sub, payload):
                sent += 1
            else:
                db.delete(sub)
        except PushNotConfigured:
            raise
        except Exception:  # one broken device must not stop the others
            log.exception("push to subscription %s failed", sub.id)
    db.commit()
    return sent
