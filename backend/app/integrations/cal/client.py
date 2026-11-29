"""Bounded, host-pinned Cal.com transport. Only finite operations may select paths."""

import asyncio
import random
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from enum import StrEnum
from typing import Any

import httpx

from app.core.logging import correlation_id
from app.integrations.cal.errors import (
    AuthenticationFailure,
    AvailabilityConflict,
    BookingNotFound,
    InvalidRequest,
    MalformedResponse,
    NetworkTimeout,
    PermissionFailure,
    ProviderRejected,
    ProviderUnavailable,
    RateLimited,
    SchedulingError,
    UncertainMutation,
)


class Operation(StrEnum):
    PROFILE = "profile"
    DEFAULT_SCHEDULE = "default_schedule"
    SCHEDULE = "schedule"
    EVENT_TYPES = "event_types"
    EVENT_TYPE = "event_type"
    UPDATE_EVENT_TYPE = "update_event_type"
    CREATE_EVENT_TYPE = "create_event_type"
    BOOKINGS = "bookings"
    BOOKING = "booking"
    SLOTS = "slots"
    CREATE = "create"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"


ENDPOINTS: dict[Operation, tuple[str, str, str | None]] = {
    Operation.PROFILE: ("GET", "me", None),
    Operation.DEFAULT_SCHEDULE: ("GET", "schedules/default", "2024-06-11"),
    Operation.SCHEDULE: ("GET", "schedules/{uid}", "2024-06-11"),
    Operation.EVENT_TYPES: ("GET", "event-types", "2026-06-12"),
    Operation.EVENT_TYPE: ("GET", "event-types/{uid}", "2026-06-12"),
    Operation.UPDATE_EVENT_TYPE: ("PATCH", "event-types/{uid}", "2026-06-12"),
    Operation.CREATE_EVENT_TYPE: ("POST", "event-types", "2026-06-12"),
    Operation.BOOKINGS: ("GET", "bookings", "2026-05-01"),
    Operation.BOOKING: ("GET", "bookings/{uid}", "2026-02-25"),
    Operation.SLOTS: ("GET", "slots", "2024-09-04"),
    Operation.CREATE: ("POST", "bookings", "2026-02-25"),
    Operation.CANCEL: ("POST", "bookings/{uid}/cancel", "2026-02-25"),
    Operation.RESCHEDULE: ("POST", "bookings/{uid}/reschedule", "2026-02-25"),
}


def valid_base_url(value: str) -> str:
    try:
        url = httpx.URL(value)
        if (
            url.scheme != "https"
            or not url.host
            or url.userinfo
            or url.query
            or url.fragment
            or url.path.rstrip("/") != "/v2"
        ):
            raise ValueError
    except (ValueError, httpx.InvalidURL):
        raise ValueError("Cal.com requires a trusted HTTPS base URL ending in /v2.") from None
    return str(url).rstrip("/") + "/"


def safe_uid(value: str) -> str:
    import re

    if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", value):
        raise InvalidRequest()
    return value


def retry_after(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        seconds = float(value)
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
        except (ValueError, TypeError, OverflowError):
            return None
    import math

    return max(0, seconds) if math.isfinite(seconds) else None


class CalClient:
    def __init__(
        self,
        key: str,
        base_url: str,
        timeout: float = 15,
        *,
        retries: int = 2,
        budget: float = 30,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if (
            not key.strip()
            or not 0 <= retries <= 4
            or not 0 < timeout <= 120
            or not 0 < budget <= 120
        ):
            raise ValueError("Invalid Cal.com client configuration.")
        self.base_url = valid_base_url(base_url)
        self.http = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {key}"},
            timeout=httpx.Timeout(
                connect=min(timeout, 5), read=timeout, write=timeout, pool=min(timeout, 5)
            ),
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        )
        self.retries, self.budget, self.sleep = retries, budget, sleep

    async def close(self) -> None:
        await self.http.aclose()

    async def request(
        self,
        operation: Operation,
        *,
        uid: str | None = None,
        params: dict[str, str | int] | None = None,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        method, path, version = ENDPOINTS[operation]
        if "{uid}" in path:
            path = path.replace("{uid}", safe_uid(uid or ""))
        headers = {"cal-api-version": version} if version else {}
        request_id = correlation_id.get()
        if request_id:
            headers["X-Request-ID"] = request_id
        # Relative fixed paths plus redirects=False prohibit user-selected hosts and URLs.
        started = time.monotonic()
        last: SchedulingError = ProviderUnavailable()
        for attempt in range(self.retries + 1 if method == "GET" else 1):
            delay: float | None = None
            remaining = self.budget - (time.monotonic() - started)
            if remaining <= 0:
                raise last
            try:
                async with asyncio.timeout(remaining):
                    response = await self.http.request(
                        method, path, params=params, json=body, headers=headers
                    )
            except (TimeoutError, httpx.TimeoutException):
                last = NetworkTimeout() if method == "GET" else UncertainMutation()
            except httpx.RequestError:
                last = ProviderUnavailable() if method == "GET" else UncertainMutation()
            else:
                code = response.status_code
                if response.is_success:
                    try:
                        value = response.json()
                        if (
                            not isinstance(value, dict)
                            or value.get("status") != "success"
                            or "data" not in value
                        ):
                            raise ValueError
                    except (ValueError, TypeError):
                        raise (
                            MalformedResponse(http_status=code)
                            if method == "GET"
                            else UncertainMutation(http_status=code)
                        ) from None
                    return value
                if method != "GET" and (code >= 500 or code == 408 or 300 <= code < 400):
                    raise UncertainMutation(http_status=code)
                classes = {
                    400: InvalidRequest,
                    401: AuthenticationFailure,
                    403: PermissionFailure,
                    404: BookingNotFound,
                    409: AvailabilityConflict,
                    429: RateLimited,
                }
                error_type = classes.get(
                    code, ProviderUnavailable if code >= 500 else ProviderRejected
                )
                last = error_type(http_status=code)
                if code not in {408, 429, 500, 502, 503, 504} or method != "GET":
                    raise last
                if code == 429:
                    delay = retry_after(response.headers.get("Retry-After"))
            if attempt >= self.retries or method != "GET":
                raise last
            delay = (
                delay if delay is not None else min(0.25 * 2**attempt + random.uniform(0, 0.1), 2)
            )
            if delay >= self.budget - (time.monotonic() - started):
                raise last
            await self.sleep(delay)
        raise last
