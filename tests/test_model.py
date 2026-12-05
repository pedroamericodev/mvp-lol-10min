"""Quality gate of the model: a model below the minimums must not ship."""
import csv

import numpy as np
import pytest
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression

import config
from conftest import make_proba_fn

# The final model (logistic regression, notebook) reaches accuracy 0.7166 and ROC-AUC 0.8068
# on the golden dataset; the minimums sit a little below that, so a worse model fails.
MIN_ACCURACY = 0.70
MIN_ROC_AUC = 0.78

SHUFFLE_SEED = 42
MONOTONIC_TOLERANCE = 0.01

NEUTRAL = {name: 0 for name in config.FEATURES}
VERY_FAVOURABLE = {"gold_diff": 7000, "xp_diff": 5000, "kills_diff": 8,
                   "towers_diff": 2, "dragons_diff": 1, "heralds_diff": 1}


def as_row(scenario):
    return [scenario[name] for name in config.FEATURES]


@pytest.fixture(scope="module")
def golden_xy():
    with open(config.GOLDEN_PATH, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    features = np.array([[float(row[name]) for name in config.FEATURES] for row in rows])
    target = np.array([int(row[config.TARGET]) for row in rows])
    return features, target


def test_accuracy_on_golden_dataset_meets_minimum(proba_fn, evaluator):
    assert evaluator.accuracy(proba_fn) >= MIN_ACCURACY


def test_roc_auc_on_golden_dataset_meets_minimum(proba_fn, evaluator):
    assert evaluator.roc_auc(proba_fn) >= MIN_ROC_AUC


def test_trained_model_is_approved(proba_fn, evaluator):
    assert evaluator.approves(proba_fn, MIN_ACCURACY, MIN_ROC_AUC)


@pytest.mark.parametrize("strategy", ["most_frequent", "stratified"])
def test_dummy_model_is_rejected(evaluator, golden_xy, strategy):
    features, labels = golden_xy
    dummy = DummyClassifier(strategy=strategy, random_state=SHUFFLE_SEED).fit(features, labels)
    assert not evaluator.approves(make_proba_fn(dummy), MIN_ACCURACY, MIN_ROC_AUC)


def test_model_trained_on_shuffled_labels_is_rejected(evaluator, golden_xy):
    features, labels = golden_xy
    shuffled = np.random.default_rng(SHUFFLE_SEED).permutation(labels)
    model = LogisticRegression(max_iter=1000).fit(features, shuffled)
    assert not evaluator.approves(make_proba_fn(model), MIN_ACCURACY, MIN_ROC_AUC)


def test_more_gold_for_blue_does_not_lower_the_chance(proba_fn):
    gold_values = range(config.GOLD_DIFF_MIN, config.GOLD_DIFF_MAX + 1, 1000)
    chances = proba_fn([as_row({**NEUTRAL, "gold_diff": gold}) for gold in gold_values])
    for lower, higher in zip(chances, chances[1:]):
        assert higher >= lower - MONOTONIC_TOLERANCE


def test_neutral_scenario_is_close_to_even(proba_fn):
    assert 0.35 <= proba_fn([as_row(NEUTRAL)])[0] <= 0.65


def test_very_favourable_scenario_makes_blue_the_clear_favourite(proba_fn):
    assert proba_fn([as_row(VERY_FAVOURABLE)])[0] > 0.85


def test_chances_are_probabilities(proba_fn, golden_xy):
    chances = proba_fn(golden_xy[0])
    assert ((chances >= 0) & (chances <= 1)).all()


def test_bundle_matches_the_contract(bundle):
    assert tuple(bundle["features"]) == config.FEATURES
    assert bundle["sklearn_version"] == "1.9.1"
    assert list(bundle["model"].classes_) == [0, 1]
