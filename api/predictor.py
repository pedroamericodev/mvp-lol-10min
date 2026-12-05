"""Turns the state of a game at 10 minutes into the chance of a blue team win."""
from collections.abc import Mapping

import numpy as np

from config import FEATURES

# Objective owner as seen from the blue team: one objective of each kind before 10 minutes.
OBJECTIVE_SIGN = {"blue": 1, "red": -1, "none": 0}


def build_features(body):
    """One model input row, in the FEATURES order, from the 8 request fields.

    Accepts the validated request model or a plain mapping with the same keys.
    """
    values = body if isinstance(body, Mapping) else body.model_dump()
    row = {
        "gold_diff": values["gold_diff"],
        "xp_diff": values["xp_diff"],
        "kills_diff": values["blue_kills"] - values["red_kills"],
        "towers_diff": values["blue_towers"] - values["red_towers"],
        "dragons_diff": OBJECTIVE_SIGN[values["dragon"]],
        "heralds_diff": OBJECTIVE_SIGN[values["herald"]],
    }
    return [row[name] for name in FEATURES]


class Predictor:
    """Wraps the exported bundle and answers with the chance of a blue team win."""

    BLUE_CLASS = 1

    def __init__(self, bundle):
        if tuple(bundle["features"]) != FEATURES:
            raise ValueError("model was trained with a different feature list")
        model = bundle["model"]
        classes = list(model.classes_)
        if self.BLUE_CLASS not in classes:
            raise ValueError("model does not predict the blue win class")
        self._model = model
        self._blue_column = classes.index(self.BLUE_CLASS)

    def blue_chances(self, rows):
        """Chance of a blue win for each feature row (lists in the FEATURES order)."""
        if len(rows) == 0:
            return []
        probabilities = self._model.predict_proba(np.asarray(rows, dtype=float))
        return [float(p) for p in probabilities[:, self._blue_column]]

    def blue_chance(self, row):
        """Chance of a blue win for a single feature row."""
        return self.blue_chances([row])[0]
