class DomainError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFoundError(DomainError):
    pass


class PermissionDeniedError(DomainError):
    def __init__(self, message: str = "Not enough permissions"):
        super().__init__(message)


class ConflictError(DomainError):
    pass


class BadRequestError(DomainError):
    pass
