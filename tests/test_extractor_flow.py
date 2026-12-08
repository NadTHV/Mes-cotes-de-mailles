"""Test d'intégration avec un faux client PMU et une horloge simulée."""
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from pmu_extraction.extractor import Extractor
from pmu_extraction.storage import DayState

TZ = ZoneInfo("Europe/Paris")
DAY = date(2026, 6, 1)
DEPART = datetime(2026, 6, 1, 14, 0, tzinfo=TZ)


def participant(num, cote, ordre=None):
    return {
        "numPmu": num, "nom": f"CHEVAL {num}", "statut": "PARTANT", "driver": "J. DUPONT",
        "entraineur": "E. MARTIN", "sexe": "MALES", "age": 5, "musique": "1p2p", "handicapPoids": 580,
        "gainsParticipant": {"gainsCarriere": 1000000},
        "dernierRapportDirect": {"rapport": cote}, "dernierRapportReference": {"rapport": 9.0},
        "ordreArrivee": ordre,
    }


class FakeClient:
    def __init__(self):
        self.odds = {1: 10.0, 2: 5.0}
        self.finished = False

    def programme(self, day):
        return {"reunions": [{
            "numOfficiel": 1, "pays": {"code": "FRA"}, "hippodrome": {"libelleCourt": "VINCENNES"},
            "courses": [{"numExterne": 1, "libelle": "PRIX TEST", "heureDepart": int(DEPART.timestamp() * 1000),
                         "discipline": "ATTELE", "distance": 2700, "distanceUnit": "METRE",
                         "montantTotalOffert": 63000, "statut": "PROGRAMMEE"}]}]}

    def participants(self, day, r, c):
        return [participant(n, o, (n if self.finished else None)) for n, o in self.odds.items()]

    def course(self, day, r, c):
        return {"statut": "ARRIVEE_DEFINITIVE" if self.finished else "DEPART_CONFIRME",
                "arriveeDefinitive": self.finished,
                "incidents": [{"type": "NON_PARTANT", "numeroParticipants": [9]}]}

    def rapports(self, day, r, c):
        return [
            {"typePari": "SIMPLE_GAGNANT", "rapports": [{"combinaison": "1", "dividendePourUnEuro": 310}]},
            {"typePari": "SIMPLE_PLACE", "rapports": [{"combinaison": "1", "dividendePourUnEuro": 150},
                                                       {"combinaison": "2", "dividendePourUnEuro": 120}]},
            {"typePari": "TIERCE", "rapports": [{"combinaison": "1-2-3", "dividendePourUnEuro": 99999}]},
        ]


def test_full_flow_writes_a_single_file(tmp_path):
    client = FakeClient()
    state = DayState(DAY, tmp_path / "2026_06_01_etat.json")
    clock = {"now": datetime(2026, 6, 1, 10, 0, tzinfo=TZ)}
    ext = Extractor(DAY, client, state, clock=lambda: clock["now"])
    ext.refresh_programme(clock["now"], force=True)

    ext.tick()  # relevé d'ouverture 10h
    assert len(state.races["R1C1"]["snapshots"]) == 1

    clock["now"] = datetime(2026, 6, 1, 12, 4, tzinfo=TZ)
    client.odds = {1: 7.0, 2: 4.9}
    ext.tick()
    snaps = state.races["R1C1"]["snapshots"]
    assert snaps[-1]["odds"] == {"1": 7.0, "2": 4.9}

    clock["now"] = DEPART + timedelta(minutes=2)
    client.finished = True
    ext.tick()
    race = state.races["R1C1"]
    assert race["finished"] and ext.all_finished()
    assert race["arrivee"] == {"1": 1, "2": 2}
    assert race["final_odds"] == {"1": 7.0, "2": 4.9}
    assert race["rapports"]["SIMPLE_GAGNANT"] == {"1": 3.1}
    assert race["non_partants"] == [9]

    # un seul fichier produit, relisible tel quel
    assert [p.name for p in tmp_path.iterdir()] == ["2026_06_01_etat.json"]
    saved = json.loads((tmp_path / "2026_06_01_etat.json").read_text(encoding="utf-8"))
    assert saved["date"] == "2026-06-01" and saved["races"]["R1C1"]["hippodrome"] == "VINCENNES"
    assert DayState.load(DAY, tmp_path / "2026_06_01_etat.json").races["R1C1"]["finished"]

