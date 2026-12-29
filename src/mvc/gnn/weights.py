"""Store and load model parameters without importing the training code."""

import json
from functools import cache
from math import isfinite
from pathlib import Path

from .model import Model, Unit

FROZEN_WEIGHTS = Path(__file__).with_name("weights.json")


def save_weights(path: Path, model: Model, metadata: dict) -> None:
    payload = {
        "neighbor_rounds": model.neighbor_rounds,
        "layers": [[{"weights": unit.weights, "bias": unit.bias} for unit in layer]
                   for layer in model.layers],
        "training": metadata,
    }
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def read_weights(path: Path) -> Model:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rounds = payload["neighbor_rounds"]
    if type(rounds) is not int or rounds < 1:
        raise ValueError(f"{path}: invalid neighbor round count")
    inputs = rounds + 1
    layers = []
    for raw_layer in payload["layers"]:
        if not raw_layer:
            raise ValueError(f"{path}: every layer must have at least one unit")
        layer = []
        for unit in raw_layer:
            weights, bias = unit["weights"], unit["bias"]
            if len(weights) != inputs or not all(isfinite(value) for value in [*weights, bias]):
                raise ValueError(f"{path}: invalid unit parameters")
            layer.append(Unit(weights, bias))
        layers.append(layer)
        inputs = len(layer)
    if len(layers) < 2 or inputs != 1:
        raise ValueError(f"{path}: expected hidden layers and one output unit")
    return Model(layers, rounds)


@cache
def frozen_model() -> Model:
    return read_weights(FROZEN_WEIGHTS)
