from pmu_extraction.pmu_parser import parse_performances, parse_pronostics, parse_rapports_autres


def test_parse_performances_keeps_own_line_and_winner():
    raw = {"participants": [{"numPmu": 3, "coursesCourues": [{
        "date": 1795388400000, "hippodrome": "X", "discipline": "PLAT", "distance": 1600, "nbParticipants": 10,
        "participants": [
            {"itsHim": False, "place": {"place": 1}, "reductionKilometrique": 70000},
            {"itsHim": True, "place": {"place": 4, "statusArrivee": "PLACE"}, "nomJockey": "A.B",
             "reductionKilometrique": 71000, "distanceAvecPrecedent": {"rawValue": "1 L"}},
        ]}]}]}
    run = parse_performances(raw)["3"][0]
    assert run["place"] == 4 and run["jockey"] == "A.B"
    assert run["vainqueur_reduction_km_ms"] == 70000 and run["ecart_precedent"] == "1 L"


def test_parse_pronostics():
    raw = {"selection": [{"num_partant": 7, "rang": 1, "cote_prob": "4/1", "commentaire": "ok"}]}
    assert parse_pronostics(raw) == [{"numero": 7, "rang": 1, "cote_probable": "4/1", "commentaire": "ok"}]


def test_parse_rapports_autres_excludes_simple_and_refunded():
    raw = [
        {"typePari": "SIMPLE_GAGNANT", "rapports": [{"combinaison": "1", "dividendePourUnEuro": 310}]},
        {"typePari": "TIERCE", "rapports": [{"combinaison": "1-2-3", "dividendePourUnEuro": 9900}]},
        {"typePari": "TRIO", "rembourse": True, "rapports": [{"combinaison": "1-2-3", "dividendePourUnEuro": 100}]},
    ]
    assert parse_rapports_autres(raw) == {"TIERCE": {"1-2-3": 99.0}}

