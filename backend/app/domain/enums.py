"""Durable vocabulary shared by models, repositories and future workflows."""

from enum import StrEnum


class Mode(StrEnum):
    MOCK = "mock"
    LIVE = "live"


class Role(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class Intent(StrEnum):
    CREATE_EVENT_TYPE = "create_event_type"
    EDIT_EVENT_TYPE = "edit_event_type"
    BOOK = "book"
    LIST = "list"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    BLOCKED = "blocked"


class ActionType(StrEnum):
    CREATE_EVENT_TYPE = "create_event_type"
    EDIT_EVENT_TYPE = "edit_event_type"
    BOOK = "book"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"


class ActionState(StrEnum):
    PENDING = "PENDING"
    CONFIRMED = "CONFIRMED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    SUPERSEDED = "SUPERSEDED"
    EXECUTING = "EXECUTING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    UNKNOWN = "UNKNOWN"
    RECONCILING = "RECONCILING"
