class XmsError(Exception):
    """Base error for XMS client operations."""


class AuthError(XmsError):
    """Login failed or session expired."""


class RecordNotFoundError(XmsError):
    """DNS record not found in zone."""


class OperationError(XmsError):
    """Panel rejected an operation."""
