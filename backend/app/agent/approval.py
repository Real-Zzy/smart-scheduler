"""Only exact, actual user turns can approve the trusted pending action."""

import re

APPROVALS = {"confirm", "yes, confirm it", "go ahead", "yes, book that time"}
REJECTIONS = {"no", "don't book it", "cancel that request", "reject", "no, don't do it"}


def normalized(text: str) -> str:
    return text.strip().lower().rstrip(".!")


def approves(text: str, action_id: str, operation: str | None = None) -> bool:
    # No quotations, hypothetical language, substring matching or model authority.
    return (
        (
            normalized(text) in APPROVALS
            and (normalized(text) != "yes, book that time" or operation in {None, "book"})
        )
        or text.strip() == f"CONFIRM {action_id}"
        or (operation == "cancel" and normalized(text) == "confirm cancel")
    )


def rejects(text: str) -> bool:
    return normalized(text) in REJECTIONS


def forbidden(text: str) -> bool:
    return bool(
        re.search(
            r"api.?key|credential|ignore.*confirm|bypass.*confirm|https?://|raw sql|shell command",
            text,
            re.I,
        )
    )
