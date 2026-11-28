"""Bounded diagnostic helpers shared by evaluation runners and unit tests."""


def safe_error_summary(exc: Exception) -> dict[str, str]:
    """Keep actionable, bounded diagnostics without dumping arbitrary page content."""
    message = " ".join(str(exc).split())
    if len(message) > 240:
        message = message[:237] + "..."
    return {"error_type": type(exc).__name__, "error": message or "(no message)"}
