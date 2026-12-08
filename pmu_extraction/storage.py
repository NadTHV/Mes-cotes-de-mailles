"""Fichier de données du jour (JSON) : unique sortie du projet, relu pour reprendre après un arrêt."""
import json
import os
from datetime import date
from pathlib import Path

from . import config as cfg


def day_stem(day: date) -> str:
    return day.strftime("%Y_%m_%d")


class DayState:
    def __init__(self, day: date, path: Path | None = None):
        self.day = day
        self.path = path or cfg.OUTPUT_DIR / f"{day_stem(day)}_{cfg.OUTPUT_FILE_SUFFIX}.json"
        self.data = {"date": day.isoformat(), "races": {}}

    @classmethod
    def load(cls, day: date, path: Path | None = None) -> "DayState":
        state = cls(day, path)
        if state.path.exists():
            state.data = json.loads(state.path.read_text(encoding="utf-8"))
        return state

    @property
    def races(self) -> dict:
        return self.data["races"]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, self.path)

