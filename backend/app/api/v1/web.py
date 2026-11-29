"""Local browser transport for the shared application service; no direct writes."""

import json
import secrets
from datetime import date, datetime, time, timedelta
from typing import Annotated, cast
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import StreamingResponse

from app.core.resources import Resources
from app.db.models import Action, Session
from app.domain.enums import ActionState
from app.domain.time import utc_now
from app.integrations.cal.errors import SchedulingError
from app.runtime.streams import StreamTasks
from app.schemas.agent import AgentResponse, UserTurn
from app.schemas.recovery import RecoveryInfo
from app.schemas.scheduling import BookingPage, BookingQuery, TimeRange
from app.schemas.web import (
    ActionRequest,
    ActionView,
    BrowserConfig,
    ChatRequest,
    EditableEventType,
    MessageView,
    NewSession,
    RenameSession,
    SessionView,
)
from app.schemas.working_hours import WorkingHoursView
from app.services.confirmation import ApprovalEvent
from app.services.recovery.turns import authoritative_response, preview
from app.services.web.workspace import Workspace

router = APIRouter()
COOKIE = "calpilot_browser"


def resources(request: Request) -> Resources:
    value = request.app.state.resources
    if not isinstance(value, Resources):
        raise HTTPException(503)
    return value


async def browser(request: Request) -> Workspace:
    r = resources(request)
    token = request.cookies.get(COOKIE, "")
    raw = await r.redis.get(f"calpilot:web:browser:{token}") if len(token) == 64 else None
    if not raw:
        raise HTTPException(403)
    context = json.loads(raw)
    if request.method not in {"GET", "HEAD"} and not secrets.compare_digest(
        request.headers.get("X-CSRF-Token", ""), context["csrf"]
    ):
        raise HTTPException(403)
    return Workspace(r, UUID(context["workspace"]))


Web = Annotated[Workspace, Depends(browser)]


@router.get("/config", response_model=BrowserConfig)
async def config(request: Request, response: Response) -> BrowserConfig:
    r = resources(request)
    token = request.cookies.get(COOKIE, "")
    raw = await r.redis.get(f"calpilot:web:browser:{token}") if len(token) == 64 else None
    if raw:
        context = json.loads(raw)
    else:
        token = secrets.token_hex(32)
        context = {"workspace": str(uuid4()), "csrf": secrets.token_hex(32)}
        await r.redis.set(f"calpilot:web:browser:{token}", json.dumps(context))
    response.set_cookie(
        COOKIE, token, httponly=True, samesite="strict", max_age=2592000, path="/api"
    )
    response.headers["Cache-Control"] = "no-store"
    settings = r.settings
    live = settings.app_mode.value == "live"
    return BrowserConfig(
        mode=settings.app_mode,
        timezone=settings.default_timezone,
        model=settings.openai_model if live else None,
        cal_configured=bool(settings.cal_api_key.get_secret_value()),
        model_configured=bool(settings.openai_api_key.get_secret_value()),
        csrf=context["csrf"],
        provider="simulated"
        if not live
        else "configured"
        if settings.cal_api_key.get_secret_value()
        else "unconfigured",
    )


@router.get("/account")
async def account(w: Web) -> dict[str, str]:
    try:
        profile = await w.r.scheduling.for_workspace(w.id).for_session(w.id).account.get(fresh=True)
    except Exception:
        raise HTTPException(503) from None
    return {
        "status": "connected",
        "timezone": profile.timezone,
        "provider": "Mock scheduler" if w.mode.value == "mock" else "Cal.com",
    }


@router.post("/sessions", response_model=SessionView, status_code=201)
async def create(body: NewSession, w: Web) -> SessionView:
    return await w.create(body.timezone)


@router.get("/sessions", response_model=list[SessionView])
async def listing(
    w: Web, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)
) -> list[SessionView]:
    return await w.listing(offset, limit)


@router.get("/sessions/{sid}", response_model=SessionView)
async def session(sid: UUID, w: Web) -> SessionView:
    return await w.view(sid)


@router.patch("/sessions/{sid}", status_code=204)
async def rename(sid: UUID, body: RenameSession, w: Web) -> None:
    await w.update(sid, body.title)


@router.delete("/sessions/{sid}", status_code=204)
async def archive(sid: UUID, w: Web) -> None:
    await w.update(sid, archive=True)


@router.get("/sessions/{sid}/messages", response_model=list[MessageView])
async def messages(
    sid: UUID, w: Web, before: int | None = Query(None, ge=1), limit: int = Query(100, ge=1, le=200)
) -> list[MessageView]:
    return await w.messages(sid, before, limit)


def streaming(request: Request, sid: UUID, rid: UUID, execute: object) -> StreamingResponse:
    from collections.abc import Awaitable, Callable

    manager = cast(StreamTasks, request.app.state.streams)
    try:
        frames = manager.start(sid, rid, cast(Callable[[], Awaitable[AgentResponse]], execute))
    except RuntimeError:
        raise HTTPException(429) from None
    return StreamingResponse(
        frames,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store",
            "X-Accel-Buffering": "no",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/chat/stream")
async def chat(body: ChatRequest, request: Request, w: Web) -> StreamingResponse:
    await w.own(body.session_id)
    text = body.text.strip()
    if not text:
        raise HTTPException(422)
    if (
        body.event_type_edit is not None or body.event_type_create is not None
    ) and body.candidate_id:
        raise HTTPException(422)
    if body.candidate_id:
        ctx = await w.context(body.session_id)
        if (
            body.candidate_set != ctx.graph_run
            or not ctx.candidates_expire_at
            or datetime.fromisoformat(ctx.candidates_expire_at) <= utc_now()
        ):
            raise HTTPException(409)
        choices = (
            ctx.slot_candidates
            if ctx.candidate_kind == "slot"
            else [{"uid": b.uid} for b in ctx.booking_candidates]
        )
        indices = [
            i
            for i, c in enumerate(choices, 1)
            if str(c.get("candidate_id", c.get("uid", c.get("start")))) == body.candidate_id
        ]
        if not indices:
            # Slot IDs are their verified ordinal in this exact saved candidate set.
            if (
                ctx.candidate_kind == "slot"
                and body.candidate_id.isdigit()
                and 1 <= int(body.candidate_id) <= len(choices)
            ):
                indices = [int(body.candidate_id)]
            else:
                raise HTTPException(409)
        text = str(indices[0])

    async def execute() -> AgentResponse:
        result = await w.r.conversation(w.id).turn(
            body.session_id,
            UserTurn(
                request_id=body.request_id,
                text=text,
                event_type_edit=body.event_type_edit,
                event_type_create=body.event_type_create,
            ),
        )
        async with w.r.database.sessions() as db, db.begin():
            owner = await db.get(Session, body.session_id, with_for_update=True)
            assert owner is not None
            if owner.title == "New conversation":
                owner.title = text[:80]
            owner.updated_at = utc_now()
        return result

    return streaming(request, body.session_id, body.request_id, execute)


@router.get("/actions/{aid}", response_model=ActionView)
async def action(aid: UUID, session_id: UUID, w: Web) -> ActionView:
    p, state = await w.action(session_id, aid)
    async with w.r.database.sessions() as db:
        a = await db.get(Action, aid)
        assert a is not None
        result = (
            preview(a, (await w.view(session_id)).timezone)
            if state == ActionState.PENDING
            else authoritative_response(a)
        )
    if state == ActionState.PENDING:
        # Reading an existing preview is not checkpoint or interrupted-turn recovery.
        result.recovery_info = None
        result.text = "Review this operation and explicitly approve only these exact details."
    return ActionView(pending=p, state=state, response=result)


@router.post("/actions/{aid}/{operation}")
async def action_command(
    aid: UUID, operation: str, body: ActionRequest, request: Request, w: Web
) -> StreamingResponse:
    if operation not in {"confirm", "reject", "reconcile"}:
        raise HTTPException(404)
    p, state = await w.action(body.session_id, aid)
    if (
        body.mode != p.mode
        or body.payload_hash != p.payload_hash
        or body.expires_at != p.expires_at
    ):
        raise HTTPException(409)
    if operation in {"confirm", "reject"}:
        view = await w.view(body.session_id)
        if state != ActionState.PENDING or view.pending != p or p.expires_at <= utc_now():
            raise HTTPException(409)

    async def execute() -> AgentResponse:
        agent = w.r.conversation(w.id)
        if operation == "reconcile":
            result = await agent.recovery(body.session_id).reconcile(aid)
            return AgentResponse(
                text="The requested state is verified."
                if result.state == ActionState.SUCCEEDED
                else (
                    "The outcome remains unverified. Manual review may be required; "
                    "no mutation was retried."
                ),
                action_state=result.state.value,
                booking_status=result.booking.status.value if result.booking else None,
                recovery_info=RecoveryInfo(
                    status=result.outcome.value,
                    causal_proof=result.causal_proof,
                    safe_next_actions=["list", "manual_review"],
                ),
            )
        event = ApprovalEvent.trusted_button(body.request_id, p)
        return await agent.button_turn(
            body.session_id,
            UserTurn(
                request_id=body.request_id, text="Confirm" if operation == "confirm" else "No"
            ),
            event,
        )

    return streaming(request, body.session_id, body.request_id, execute)


@router.get("/working-hours", response_model=WorkingHoursView | None)
async def working_hours(w: Web, response: Response) -> WorkingHoursView | None:
    response.headers["Cache-Control"] = "no-store"
    services = w.r.scheduling.for_workspace(w.id).for_session(w.id)
    try:
        return await services.working_hours.get()
    except SchedulingError:
        raise HTTPException(503, "Working hours unavailable.") from None


@router.get("/event-types/summary")
async def event_type_summary(w: Web) -> dict[str, int]:
    events = await w.r.scheduling.for_workspace(w.id).for_session(w.id).event_types.list(fresh=True)
    return {"total": len(events)}


@router.get("/event-types", response_model=list[EditableEventType])
async def event_types(w: Web, session_id: UUID) -> list[EditableEventType]:
    await w.own(session_id)
    events = await w.r.scheduling.for_workspace(w.id).for_session(session_id).event_types.editable()
    return [EditableEventType(id=e.id, **e.settings().model_dump()) for e in events]


@router.get("/agenda", response_model=BookingPage)
async def agenda(
    w: Web, timezone: str = "America/New_York", day: date | None = None
) -> BookingPage:
    try:
        zone = ZoneInfo(timezone)
        now = utc_now().astimezone(zone)
        selected_day = day or now.date()
        start = datetime.combine(selected_day, time.min, zone)
        end = datetime.combine(selected_day + timedelta(days=1), time.min, zone)
        return (
            await w.r.scheduling.for_workspace(w.id)
            .for_session(w.id)
            .bookings.list(BookingQuery(window=TimeRange(start=start, end=end)))
        )
    except Exception:
        raise HTTPException(503) from None
