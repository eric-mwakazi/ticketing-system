"""
Alerts from Prometheus Alertmanager.

- `POST /api/alerts/webhook`: Alertmanager calls this with an API key
  (see alert_keys.py), no login.
- `GET /api/alerts`: admins, newest first.
- `GET /api/alerts/stream`: admins, Server-Sent Events. Sends the newest
  events first, then each new one as it arrives.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Header, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select

import app.api.utils as utils
from app.api.alert_keys import authenticate_key
from app.api.deps import AdminUser, DbSession
from app.database import SessionLocal
from app.models import AlertEvent
from app.schemas import AlertmanagerPayload

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/alerts", tags=["alerts"])

POLL_SECONDS = 2.0
KEEPALIVE_SECONDS = 15.0


def alert_out(a: AlertEvent) -> dict[str, Any]:
    return {
        "id": a.id,
        "fingerprint": a.fingerprint,
        "status": a.status,
        "name": a.name,
        "severity": a.severity,
        "summary": a.summary,
        "description": a.description,
        "labels": a.labels,
        "starts_at": a.starts_at.isoformat() if a.starts_at else None,
        "ends_at": a.ends_at.isoformat() if a.ends_at else None,
        "received_at": a.received_at.isoformat(),
    }


def _parse_time(value: str | None) -> datetime | None:
    """Alertmanager sends RFC 3339; "0001-01-01T00:00:00Z" means unset."""
    if not value or value.startswith("0001-"):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@router.post("/webhook")
def receive_webhook(
    body: AlertmanagerPayload,
    db: DbSession,
    authorization: Annotated[str | None, Header()] = None,
) -> dict[str, Any]:
    """Alertmanager webhook: store one event per alert in the payload.

    Send `Authorization: Bearer <api key>` (see POST /api/alerts/keys).
    """
    authenticate_key(db, authorization)
    for item in body.alerts:
        labels = item.labels
        db.add(
            AlertEvent(
                fingerprint=item.fingerprint or "",
                status=item.status,
                name=labels.get("alertname", "unknown")[:200],
                severity=labels.get("severity", "warning")[:20],
                summary=item.annotations.get("summary", "")[:400],
                description=item.annotations.get("description", ""),
                labels=labels,
                starts_at=_parse_time(item.startsAt),
                ends_at=_parse_time(item.endsAt),
            )
        )
    db.commit()
    logger.info("Stored %d alert event(s)", len(body.alerts))
    return utils.resp(
        status.HTTP_200_OK, "success", "received", {"stored": len(body.alerts)}
    )


@router.get("")
def list_alerts(
    _admin: AdminUser,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> dict[str, Any]:
    rows = db.scalars(
        select(AlertEvent).order_by(AlertEvent.id.desc()).limit(limit)
    )
    return utils.resp(
        status.HTTP_200_OK,
        "success",
        "alerts",
        {"alerts": [alert_out(a) for a in rows]},
    )


def _events_after(last_id: int) -> list[dict[str, Any]]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(AlertEvent)
            .where(AlertEvent.id > last_id)
            .order_by(AlertEvent.id)
            .limit(200)
        )
        return [alert_out(a) for a in rows]


def _latest_id() -> int:
    with SessionLocal() as db:
        return (
            db.scalar(select(AlertEvent.id).order_by(AlertEvent.id.desc())) or 0
        )


def _sse(event: str, data: Any, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id is not None else ""
    return f"{head}event: {event}\ndata: {json.dumps(data)}\n\n"


async def _stream(after: int) -> AsyncIterator[str]:
    last_id = after
    idle = 0.0
    yield "retry: 5000\n\n"
    while True:
        events = await asyncio.to_thread(_events_after, last_id)
        for event in events:
            last_id = event["id"]
            yield _sse("alert", event, last_id)
            idle = 0.0
        if not events and idle >= KEEPALIVE_SECONDS:
            yield ": keepalive\n\n"  # keeps proxies from closing the stream
            idle = 0.0
        await asyncio.sleep(POLL_SECONDS)
        idle += POLL_SECONDS


@router.get("/stream")
async def stream_alerts(
    _admin: AdminUser,
    after: Annotated[
        int | None,
        Query(
            ge=0,
            description="Only events with a higher id. Default: new ones only",
        ),
    ] = None,
) -> StreamingResponse:
    """Server-Sent Events. Send `after=<last id seen>` to resume."""
    start = after if after is not None else await asyncio.to_thread(_latest_id)
    return StreamingResponse(
        _stream(start),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # nginx: do not buffer the stream
        },
    )
