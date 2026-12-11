"""Transformation des réponses JSON de l'API PMU en structures simples (dict)."""
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config as cfg


def race_key(reunion: int, course: int) -> str:
    return f"R{reunion}C{course}"


def _ms_to_iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, ZoneInfo(cfg.TIMEZONE)).isoformat()


def _discipline_label(course: dict) -> str:
    code = course.get("discipline", "")
    if code in cfg.DISCIPLINE_LABELS:
        return cfg.DISCIPLINE_LABELS[code]
    if course.get("specialite") == "OBSTACLE":
        return "Obstacle"
    return code.replace("_", " ").capitalize() or "Inconnue"


def _terrain(course: dict) -> dict:
    """Terrain / piste (renseignés surtout pour le plat et l'obstacle)."""
    pen = course.get("penetrometre")
    if isinstance(pen, dict):
        intitule, valeur = pen.get("intitule"), pen.get("valeurMesure")
    else:
        intitule, valeur = pen, None
    return {"terrain": intitule, "penetrometre": valeur, "type_piste": course.get("typePiste")}


def parse_programme(programme: dict) -> dict:
    """Retourne {clé_course: métadonnées} pour toutes les courses du programme."""
    races = {}
    for reunion in programme.get("reunions", []):
        pays_code = (reunion.get("pays") or {}).get("code", "")
        hippodrome = (reunion.get("hippodrome") or {}).get("libelleCourt", "")
        meteo = reunion.get("meteo") or {}
        for course in reunion.get("courses", []):
            num_r, num_c = reunion["numOfficiel"], course["numExterne"]
            unit = course.get("distanceUnit", "METRE")
            races[race_key(num_r, num_c)] = {
                "reunion": num_r,
                "course": num_c,
                "hippodrome": hippodrome,
                "pays": cfg.LABEL_FRANCE if pays_code == cfg.COUNTRY_FRANCE_CODE else cfg.LABEL_ABROAD,
                "libelle": course.get("libelle", ""),
                "heure_depart": _ms_to_iso(course["heureDepart"]),
                "discipline": _discipline_label(course),
                "distance": course.get("distance") if unit == "METRE" else None,
                "gains_total": course.get("montantTotalOffert") or course.get("montantPrix"),
                "statut": course.get("statut", ""),
                "specialite": course.get("specialite"),
                "parcours": course.get("parcours"),
                "corde_course": course.get("corde"),
                "condition_sexe": course.get("conditionSexe"),
                "categorie": course.get("categorieParticularite"),
                "nb_partants_declares": course.get("nombreDeclaresPartants"),
                "conditions": course.get("conditions"),
                "condition_age": course.get("conditionAge"),
                "allocations": [course.get(f"montantOffert{n}") for n in ("1er", "2eme", "3eme", "4eme", "5eme")],
                "course_dedoublee": course.get("numCourseDedoublee"),
                "statut_reunion": reunion.get("statut"),
                "nature_reunion": reunion.get("nature"),
                "meteo_temperature": meteo.get("temperature"),
                "meteo_nebulosite": meteo.get("nebulositeLibelleCourt"),
                "meteo_vent_force": meteo.get("forceVent"),
                "meteo_vent_direction": meteo.get("directionVent"),
                **_terrain(course),
            }
    return races


def parse_course_details(course: dict) -> dict:
    """Infos issues du détail d'une course (non-partants, terrain) — fusionnées dans la course."""
    details = {k: v for k, v in _terrain(course).items() if v is not None}
    incidents = course.get("incidents") or []
    non_partants = sorted(
        {n for i in incidents if i.get("type") == "NON_PARTANT" for n in i.get("numeroParticipants", [])}
    )
    details["non_partants"] = non_partants
    details["incidents"] = [
        {"type": i.get("type"), "numeros": i.get("numeroParticipants", [])}
        for i in incidents
        if i.get("type") != "NON_PARTANT"
    ]
    if course.get("dureeCourse") is not None:
        details["duree_course_ms"] = course["dureeCourse"]
    if course.get("ordreArrivee"):  # liste de groupes : une case contient plusieurs numéros en cas d'ex æquo
        details["ordre_arrivee"] = course["ordreArrivee"]
    texte = (course.get("commentaireApresCourse") or {}).get("texte")
    if texte:
        details["commentaire_apres_course"] = texte
    return details


def parse_rapports(raw: list) -> dict:
    """Rapports définitifs Simple Gagnant / Simple Placé : {pari: {numéro: dividende pour 1 €}}."""
    wanted = {"SIMPLE_GAGNANT", "SIMPLE_PLACE"}
    result: dict = {}
    for bet in raw or []:
        kind = bet.get("typePari")
        if kind not in wanted:
            continue
        for rap in bet.get("rapports", []):
            combo, value = rap.get("combinaison"), rap.get("dividendePourUnEuro")
            if combo and value is not None and str(combo).isdigit():
                result.setdefault(kind, {})[str(combo)] = value / 100
    return result


def parse_rapports_autres(raw: list) -> dict:
    """Rapports définitifs des autres paris (Couplé, Trio, Tiercé…) : {pari: {combinaison: dividende pour 1 €}}."""
    skipped = {"SIMPLE_GAGNANT", "SIMPLE_PLACE"}
    result: dict = {}
    for bet in raw or []:
        kind = bet.get("typePari")
        if not kind or kind in skipped or bet.get("rembourse"):
            continue
        for rap in bet.get("rapports", []):
            combo, value = rap.get("combinaison"), rap.get("dividendePourUnEuro")
            if combo and value is not None:
                result.setdefault(kind, {})[str(combo)] = value / 100
    return result


def parse_performances(raw: dict) -> dict:
    """Historique par cheval : {numéro: [dernières courses avec la ligne du cheval et le vainqueur]}."""
    result: dict = {}
    for horse in (raw or {}).get("participants", []):
        runs = []
        for cc in horse.get("coursesCourues") or []:
            lines = cc.get("participants") or []
            me = next((x for x in lines if x.get("itsHim")), {})
            winner = next((x for x in lines if (x.get("place") or {}).get("place") == 1), {})
            place = me.get("place") or {}
            runs.append({
                "date": _ms_to_iso(cc["date"]) if cc.get("date") else None,
                "hippodrome": cc.get("hippodrome"),
                "discipline": cc.get("discipline"),
                "distance": cc.get("distance"),
                "allocation": cc.get("allocation"),
                "terrain": cc.get("etatTerrain"),
                "nb_partants": cc.get("nbParticipants"),
                "temps_premier_ms": cc.get("tempsDuPremier"),
                "place": place.get("place"),
                "statut_arrivee": place.get("statusArrivee"),
                "jockey": me.get("nomJockey"),
                "poids": me.get("poidsJockey"),
                "corde": me.get("corde"),
                "reduction_km_ms": me.get("reductionKilometrique"),
                "ecart_precedent": (me.get("distanceAvecPrecedent") or {}).get("rawValue"),
                "oeilleres": me.get("oeillere"),
                "vainqueur_reduction_km_ms": winner.get("reductionKilometrique"),
            })
        result[str(horse.get("numPmu"))] = runs
    return result


def parse_pronostics(raw: dict) -> list:
    """Pronostic expert : [{numero, rang, cote_probable, commentaire}]."""
    return [
        {"numero": s.get("num_partant"), "rang": s.get("rang"), "cote_probable": s.get("cote_prob"),
         "commentaire": s.get("commentaire")}
        for s in (raw or {}).get("selection", [])
    ]


def _rapport(node):
    if isinstance(node, dict):
        value = node.get("rapport")
        return float(value) if value is not None else None
    return None


def _euros(value):
    return round(value / 100) if value is not None else None


def parse_participants(raw: list) -> dict:
    """Retourne {numéro: infos du cheval + cotes + arrivée}."""
    horses = {}
    for p in raw:
        number = str(p["numPmu"])
        gp = p.get("gainsParticipant") or {}
        gains = gp.get("gainsCarriere")
        weight = p.get("handicapPoids")
        statut = p.get("statut", "")
        horses[number] = {
            "numero": p["numPmu"],
            "nom": p.get("nom", ""),
            "jockey": p.get("driver", ""),
            "entraineur": p.get("entraineur", ""),
            "proprietaire": p.get("proprietaire", ""),
            "sexe": cfg.SEX_LABELS.get(p.get("sexe"), p.get("sexe", "")),
            "age": p.get("age"),
            "corde": p.get("placeCorde"),
            "valeur_handicap": p.get("handicapValeur"),
            "poids": weight / 10 if weight else None,
            "musique": p.get("musique", ""),
            "gains": _euros(gains),
            "statut": statut,
            "race": p.get("race"),
            "robe": (p.get("robe") or {}).get("libelleCourt"),
            "oeilleres": p.get("oeilleres"),
            "deferre": p.get("deferre"),
            "allure": p.get("allure"),
            "nb_courses": p.get("nombreCourses"),
            "nb_victoires": p.get("nombreVictoires"),
            "nb_places": p.get("nombrePlaces"),
            "nb_2emes": p.get("nombrePlacesSecond"),
            "nb_3emes": p.get("nombrePlacesTroisieme"),
            "gains_victoires": _euros(gp.get("gainsVictoires")),
            "gains_annee": _euros(gp.get("gainsAnneeEnCours")),
            "gains_annee_precedente": _euros(gp.get("gainsAnneePrecedente")),
            "pere": p.get("nomPere"),
            "mere": p.get("nomMere"),
            "pere_mere": p.get("nomPereMere"),
            "incident": p.get("incident"),
            "commentaire_apres_course": (p.get("commentaireApresCourse") or {}).get("texte"),
            "ecart_precedent": (p.get("distanceChevalPrecedent") or {}).get("libelleCourt"),
            "poids_condition_monte": p.get("poidsConditionMonte"),
            "engagement": p.get("engagement"),
            "gains_place": _euros(gp.get("gainsPlace")),
            "id_cheval": p.get("idCheval"),
            "eleveur": p.get("eleveur"),
            "pays_cheval": p.get("pays"),
            "pays_entrainement": p.get("paysEntrainement"),
            "jument_pleine": p.get("jumentPleine"),
            "poids_monte_change": p.get("poidsConditionMonteChange"),
            "avis_entraineur": p.get("avisEntraineur"),
            "driver_change": p.get("driverChange"),
            "inedit": p.get("indicateurInedit"),
            "handicap_distance": p.get("handicapDistance"),
            "supplement": p.get("supplement"),
            "temps_obtenu_ms": p.get("tempsObtenu"),
            "reduction_km_ms": p.get("reductionKilometrique"),
            "cote": _rapport(p.get("dernierRapportDirect")) if statut == "PARTANT" else None,
            "cote_reference": _rapport(p.get("dernierRapportReference")) if statut == "PARTANT" else None,
            "arrivee": p.get("ordreArrivee"),
        }
    return horses

