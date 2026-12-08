"""Calcul des horaires de relevé de cotes d'une course."""
from datetime import datetime, timedelta


def snapshot_slots(
    depart: datetime,
    phases: list,
    window_start: datetime,
    window_end: datetime,
    opening: datetime | None = None,
) -> list[datetime]:
    """Liste triée des horaires de relevé d'une course.

    - `opening` : relevé d'ouverture (10h) si la course part après.
    - `phases`  : [(min_avant_début, min_avant_fin, pas)], bornes incluses.
    Seuls les horaires dans [window_start, min(depart, window_end)] sont conservés.
    """
    slots = set()
    for start_min, end_min, step in phases:
        minutes = start_min
        while minutes >= end_min:
            slots.add(depart - timedelta(minutes=minutes))
            minutes -= step
    if opening is not None and opening < depart:
        slots.add(opening)
    upper = min(depart, window_end)
    return sorted(s for s in slots if window_start <= s <= upper)


def due_slots(slots: list[datetime], done: set[str], now: datetime) -> list[datetime]:
    """Horaires échus (<= now) et pas encore traités."""
    return [s for s in slots if s <= now and s.isoformat() not in done]

