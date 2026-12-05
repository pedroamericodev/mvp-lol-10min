"""Shared fixtures: the trained model bundle, its probability function and the golden dataset.

The API client lives in test_api.py, so these fixtures work even before app.py exists.
"""
import numpy as np
import pytest

import config
from evaluator import Evaluator
from model_loader import ModelLoader


def make_proba_fn(model):
    """Wraps a fitted classifier into a function rows -> probabilities of blue_wins == 1."""
    column = list(model.classes_).index(1)

    def proba_fn(rows):
        return model.predict_proba(np.asarray(rows, dtype=float))[:, column]

    return proba_fn


@pytest.fixture(scope="session")
def bundle():
    return ModelLoader(config.MODEL_PATH, config.MODEL_SHA256).load()


@pytest.fixture(scope="session")
def proba_fn(bundle):
    return make_proba_fn(bundle["model"])


@pytest.fixture(scope="session")
def evaluator():
    return Evaluator.from_file(config.GOLDEN_PATH)
