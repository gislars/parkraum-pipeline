"""Fehler, die Nutzer ohne Stacktrace verstehen sollen."""


class ParkraumError(Exception):
    """Erwartbarer Fehler mit einer Meldung, die den nächsten Schritt nennt."""
