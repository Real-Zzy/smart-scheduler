"""Sanitized provider errors. Raw bodies, URLs and exception messages are never retained."""


class SchedulingError(Exception):
    code = "scheduling_error"

    def __init__(self, *, http_status: int | None = None) -> None:
        self.http_status = http_status
        super().__init__(self.code)


class InvalidRequest(SchedulingError):
    code = "invalid_request"


class AuthenticationFailure(SchedulingError):
    code = "authentication_failure"


class PermissionFailure(SchedulingError):
    code = "permission_failure"


class BookingNotFound(SchedulingError):
    code = "booking_not_found"


class UnsupportedEventType(SchedulingError):
    code = "unsupported_event_type"


class AvailabilityConflict(SchedulingError):
    code = "availability_conflict"


class RateLimited(SchedulingError):
    code = "rate_limited"


class ProviderUnavailable(SchedulingError):
    code = "provider_unavailable"


class NetworkTimeout(SchedulingError):
    code = "network_timeout"


class MalformedResponse(SchedulingError):
    code = "malformed_provider_response"


class UncertainMutation(SchedulingError):
    code = "uncertain_mutation"


class ProviderRejected(SchedulingError):
    code = "provider_rejected"


class AuthorizationFailure(SchedulingError):
    code = "authorization_failure"
