class PygetpapersError(Exception):
    """Exception raised by pygetpapers."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message
