from datetime import datetime, timezone


def utcnow() -> datetime:
    """Aktuelle Zeit in UTC ohne Zeitzonenangabe (so speichert die Datenbank)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
