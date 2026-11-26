"""Read-only account checks; intentionally not the production scheduling adapter."""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
from dataclasses import asdict, dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, cast
from urllib.parse import quote

import httpx
from dotenv import load_dotenv

Status = Literal["VERIFIED", "FAILED", "BLOCKED", "NOT_TESTED"]
API_VERSIONS = {
    "profile": None,
    "event_types": "2026-06-12",
    "bookings": "2026-05-01",
    "slots": "2024-09-04",
    "booking": "2026-02-25",
}
PATHS = {
    "profile": "/me",
    "event_types": "/event-types",
    "bookings": "/bookings",
    "slots": "/slots",
    "booking": "/bookings/{bookingUid}",
}


@dataclass(frozen=True)
class Result:
    """Only fixed, allowlisted observations may leave the process."""

    check: str
    endpoint: str
    version: str | None
    status: Status
    http_status: int | None
    observation: str


def result(check: str, status: Status, note: str, code: int | None = None) -> Result:
    return Result(check, PATHS[check], API_VERSIONS[check], status, code, note)


def valid_data(check: str, data: object) -> bool:
    """Check the subset needed for discovery without persisting account data."""
    if check in {"bookings", "event_types"}:
        return isinstance(data, list) and all(isinstance(item, dict) for item in data)
    if check == "slots":
        return isinstance(data, dict) and all(
            isinstance(slots, list)
            and all(isinstance(slot, dict) and isinstance(slot.get("start"), str) for slot in slots)
            for slots in data.values()
        )
    if check == "profile":
        return isinstance(data, dict) and isinstance(data.get("id"), int)
    return (isinstance(data, dict) and isinstance(data.get("uid"), str)) or (
        isinstance(data, list)
        and bool(data)
        and all(isinstance(item, dict) and isinstance(item.get("uid"), str) for item in data)
    )


async def request_check(
    client: httpx.AsyncClient,
    check: str,
    *,
    params: dict[str, str | int] | None = None,
    uid: str | None = None,
) -> tuple[Result, object]:
    version = API_VERSIONS[check]
    headers = {"cal-api-version": version} if version else {}
    path = PATHS[check].replace("{bookingUid}", quote(uid or "", safe=""))
    try:
        response = await client.get(path.lstrip("/"), headers=headers, params=params)
    except httpx.TimeoutException:
        return result(check, "FAILED", "HTTP timeout; no retry performed."), None
    except httpx.RequestError:
        return result(check, "FAILED", "Network request failed; details suppressed."), None
    code = response.status_code
    if not response.is_success:
        note = {
            401: "Authentication rejected.",
            403: "Access forbidden for this credential.",
            429: "Rate limited; no retry performed.",
        }.get(code, "Unexpected HTTP status; body suppressed.")
        return result(check, "FAILED", note, code), None
    try:
        payload = response.json()
    except ValueError:
        return result(check, "FAILED", "Response is not valid JSON.", code), None
    if (
        not isinstance(payload, dict)
        or payload.get("status") != "success"
        or not valid_data(check, payload.get("data"))
    ):
        return result(check, "FAILED", "Unexpected response schema; body suppressed.", code), None
    data = payload["data"]
    note = "Valid empty result." if not data else "Expected response structure received."
    return result(check, "VERIFIED", note, code), data


async def verify(
    api_key: str,
    *,
    base_url: str = "https://api.cal.com/v2",
    timeout: float = 15,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[Result]:
    if not api_key.strip():
        return [result(c, "BLOCKED", "CAL_API_KEY is missing.") for c in PATHS]
    url = httpx.URL(base_url)
    if url.scheme != "https" or not url.host or url.userinfo or url.query or url.fragment:
        raise ValueError(
            "CAL_API_BASE_URL must be an HTTPS URL without credentials, query or fragment."
        )
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("HTTP timeout must be a positive finite number.")
    results: list[Result] = []
    async with httpx.AsyncClient(
        base_url=base_url.rstrip("/") + "/",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=httpx.Timeout(timeout),
        follow_redirects=False,
        trust_env=False,
        transport=transport,
    ) as client:
        profile, _ = await request_check(client, "profile")
        results.append(profile)
        event_types, event_data = await request_check(client, "event_types")
        results.append(event_types)
        bookings, booking_data = await request_check(client, "bookings", params={"limit": 10})
        results.append(bookings)
        # Discover only identifiers actually returned by this account. A single page is
        # sufficient for this smoke check; production listing must paginate fully.
        events = cast(list[dict[str, object]], event_data) if isinstance(event_data, list) else []
        event_id = next(
            (e["id"] for e in events if type(e.get("id")) is int and cast(int, e["id"]) > 0),
            None,
        )
        if event_id is None:
            results.append(result("slots", "BLOCKED", "No valid event type ID was discovered."))
        else:
            start = datetime.now(UTC) + timedelta(days=1)
            slots, _ = await request_check(
                client,
                "slots",
                params={
                    "eventTypeId": cast(int, event_id),
                    "start": start.isoformat().replace("+00:00", "Z"),
                    "end": (start + timedelta(days=7)).isoformat().replace("+00:00", "Z"),
                    "timeZone": "UTC",
                },
            )
            results.append(slots)
        items = (
            cast(list[dict[str, object]], booking_data) if isinstance(booking_data, list) else []
        )
        uid = next((b["uid"] for b in items if isinstance(b.get("uid"), str) and b["uid"]), None)
        if uid is None:
            results.append(
                result("booking", "NOT_TESTED", "No booking UID available; list may be empty.")
            )
        else:
            booking, _ = await request_check(client, "booking", uid=cast(str, uid))
            results.append(booking)
    return results


def exit_code(results: list[Result]) -> int:
    if any(r.status == "FAILED" for r in results):
        return 1
    if any(r.status == "BLOCKED" for r in results):
        return 2
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file", type=Path, default=Path(__file__).resolve().parents[1] / ".env"
    )
    args = parser.parse_args(argv)
    load_dotenv(args.env_file, override=False)
    try:
        results = asyncio.run(
            verify(
                os.getenv("CAL_API_KEY", ""),
                base_url=os.getenv("CAL_API_BASE_URL", "https://api.cal.com/v2"),
                timeout=float(os.getenv("HTTP_TIMEOUT_SECONDS", "15")),
            )
        )
    except (ValueError, httpx.InvalidURL):
        print(
            json.dumps(
                {"status": "BLOCKED", "observation": "Invalid API URL or timeout configuration."}
            )
        )
        return 2
    print(json.dumps([asdict(r) for r in results], indent=2))
    return exit_code(results)


if __name__ == "__main__":
    raise SystemExit(main())
