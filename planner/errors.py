class AppError(Exception):
    """Parent of all our errors, so callers can catch just this one."""


class InvalidInput(AppError):
    """Bad or missing data in the request."""


class NotFound(AppError):
    """An id in the request does not exist."""


class Conflict(AppError):
    """Request clashes with existing data (e.g. duplicate name)."""