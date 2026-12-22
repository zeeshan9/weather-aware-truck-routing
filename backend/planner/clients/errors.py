class UpstreamError(Exception):
    """A third-party API failed. The message is safe to show to the user."""


class NotConfigured(UpstreamError):
    pass
