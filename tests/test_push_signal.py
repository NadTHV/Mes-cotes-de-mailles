from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pmu_extraction import config as cfg
from pmu_extraction.extractor import Extractor
from pmu_extraction.storage import DayState

TZ = ZoneInfo("Europe/Paris")


def _extractor(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg, "PUSH_SIGNAL_FILE", tmp_path / "push_now")
    state = DayState(date(2026, 12, 11), tmp_path / "etat.json")
    depart = datetime(2026, 12, 11, 14, 0, tzinfo=TZ)
    state.races["R1C1"] = {"horses": {}, "snapshots": [], "done_slots": [], "final_odds": None, "arrivee": {},
                           "finished": False, "heure_depart": depart.isoformat()}
    return Extractor(date(2026, 12, 11), client=None, state=state), depart


def test_signal_only_from_t_minus_5(tmp_path, monkeypatch):
    ext, depart = _extractor(tmp_path, monkeypatch)
    early = depart - timedelta(minutes=30)
    ext._apply_snapshot("R1C1", [early], {}, early)
    ext.save_if_needed(force=True)
    assert not (tmp_path / "push_now").exists()

    t5 = depart - timedelta(minutes=5)
    ext._apply_snapshot("R1C1", [t5], {}, t5)
    ext.save_if_needed(force=True)
    assert (tmp_path / "push_now").exists()


def test_signal_sent_once_per_race(tmp_path, monkeypatch):
    ext, depart = _extractor(tmp_path, monkeypatch)
    t5 = depart - timedelta(minutes=5)
    ext._apply_snapshot("R1C1", [t5], {}, t5)
    ext.save_if_needed(force=True)
    (tmp_path / "push_now").unlink()
    t4 = depart - timedelta(minutes=4)
    ext._apply_snapshot("R1C1", [t4], {}, t4)
    ext.save_if_needed(force=True)
    assert not (tmp_path / "push_now").exists()

