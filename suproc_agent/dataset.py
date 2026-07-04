from __future__ import annotations

import json
from pathlib import Path
from typing import Any


DATASET_PATH = Path(__file__).resolve().parents[1] / "data" / "suproc_dataset.json"


def load_dataset(path: str | Path = DATASET_PATH) -> dict[str, list[dict[str, Any]]]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def all_entities(dataset: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    entities: list[dict[str, Any]] = []
    for collection in dataset.values():
        entities.extend(collection)
    return entities
