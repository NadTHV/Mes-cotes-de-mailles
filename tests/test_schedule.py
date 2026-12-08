from datetime import datetime
from zoneinfo import ZoneInfo

from pmu_extraction import config as cfg
from pmu_extraction.schedule import due_slots, snapshot_slots

TZ = ZoneInfo("Europe/Paris")


def dt(h, m=0):
    return datetime(2026, 6, 1, h, m, tzinfo=TZ)


def test_slots_phases_for_afternoon_race():
    depart = dt(15, 0)
    slots = snapshot_slots(depart, cfg.SCHEDULE_PHASES, dt(10), dt(22), dt(10))
    assert slots[0] == dt(10)  # relevé d'ouverture
    assert dt(13, 0) in slots  # T-120
    assert dt(13, 4) in slots and dt(13, 2) not in slots  # pas de 4 min
    assert dt(14, 0) in slots and dt(14, 2) in slots and dt(14, 3) not in slots  # pas de 2 min
    assert dt(14, 30) in slots and dt(14, 31) in slots  # pas de 1 min
    assert slots[-1] == depart
    # 1 ouverture + 16 (T-120..T-60) + 15 (T-58..T-30) + 30 (T-29..T-0)
    assert len(slots) == 1 + 16 + 15 + 30


def test_slots_before_window_are_dropped():
    depart = dt(11, 0)  # T-120 = 9h < 10h
    slots = snapshot_slots(depart, cfg.SCHEDULE_PHASES, dt(10), dt(22), dt(10))
    assert slots[0] == dt(10)
    assert all(s >= dt(10) for s in slots)


def test_due_slots_ignores_done():
    slots = [dt(10), dt(10, 4), dt(10, 8)]
    done = {dt(10).isoformat()}
    assert due_slots(slots, done, dt(10, 5)) == [dt(10, 4)]

