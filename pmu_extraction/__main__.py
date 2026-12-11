"""Point d'entrée : python -m pmu_extraction <commande>."""
import argparse
import logging
import sys
from datetime import date, datetime

from .extractor import Extractor, now_paris
from .pmu_client import PmuClient
from .storage import DayState


def _parse_day(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pmu_extraction", description="Extraction des données PMU")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="extraction continue (10h-22h heure de Paris)")
    run.add_argument("--date", type=_parse_day, help="jour AAAA-MM-JJ (défaut : aujourd'hui, heure de Paris)")
    run.add_argument("--max-runtime-minutes", type=float, help="arrêt propre après X minutes (relais GitHub Actions)")

    once = sub.add_parser("once", help="un seul cycle (programme, relevés dus, résultats) puis écriture du fichier")
    once.add_argument("--date", type=_parse_day)
    sub.add_parser("relay-check", help="code retour 0 si une nouvelle exécution doit prendre le relais, 1 sinon")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", stream=sys.stdout)
    day = getattr(args, "date", None) or now_paris().date()
    state = DayState.load(day)
    extractor = Extractor(day, PmuClient(), state)
    if args.command == "relay-check":
        relay = extractor.should_relay()
        logging.getLogger(__name__).info("Relais nécessaire : %s", "oui" if relay else "non")
        return 0 if relay else 1
    if args.command == "once":
        extractor.refresh_programme(now_paris(), force=True)
        extractor.tick()
        extractor.save_if_needed(force=True)
    else:
        extractor.run(max_runtime_minutes=args.max_runtime_minutes)
    logging.getLogger(__name__).info("Fichier du jour : %s", state.path.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())

