"""Seed knowledge, stored as YAML next to this file."""

import json
from pathlib import Path

import yaml

from ustaad.models import Knowledge

_DIR = Path(__file__).parent


def _by(rows: list[dict], key: str = "id") -> dict[str, dict]:
    indexed = {row[key]: row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"duplicate {key} in seed data")
    return indexed


def load_seed() -> Knowledge:
    catalog = yaml.safe_load((_DIR / "catalog.yaml").read_text(encoding="utf-8"))
    faults = yaml.safe_load((_DIR / "faults.yaml").read_text(encoding="utf-8"))["faults"]
    knowledge = Knowledge.model_validate(
        {
            "regions": _by(catalog["regions"]),
            "workshops": _by(catalog["workshops"]),
            "variants": _by(catalog["variants"]),
            "symptoms": _by(catalog["symptoms"]),
            "dtcs": _by(catalog["dtcs"], "code"),
            "checks": _by(catalog["checks"]),
            "safety": _by(catalog["hv_safety"]),
            "parts": _by(catalog["parts"]),
            "faults": _by(faults),
        }
    )
    validate(knowledge)
    return knowledge


def translations_path(lang: str) -> Path:
    return _DIR / "translations" / f"{lang}.json"


def load_translations(lang: str) -> dict[str, str]:
    """English text to `lang`, written by `python -m ustaad.translate_seed`."""
    path = translations_path(lang)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def validate(k: Knowledge) -> None:
    """Fail at start-up if a fault points to something that does not exist."""
    tags = {t for v in k.variants.values() for t in v.tags}
    first = {s.check_first for s in k.symptoms.values() if s.check_first}
    if wrong := first - {c.id for c in k.checks.values() if not c.runs_engine}:
        raise ValueError(f"checks to do before the engine runs: {sorted(wrong)}")
    for f in k.faults.values():
        missing = (
            (f.symptoms.keys() - k.symptoms.keys())
            | (f.dtcs.keys() - k.dtcs.keys())
            | (f.checks.keys() - k.checks.keys())
            | (set(f.repair.parts) - k.parts.keys())
            | ({f.applies} - tags)
        )
        if missing:
            raise ValueError(f"fault {f.id} refers to unknown ids: {sorted(missing)}")
        links = [*f.symptoms.values(), *f.dtcs.values(), *f.checks.values()]
        if not all(0 < p < 1 for p in links):
            raise ValueError(f"fault {f.id} has a probability outside 0..1")
