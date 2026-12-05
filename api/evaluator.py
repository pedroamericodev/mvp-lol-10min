"""Measures a model against the golden dataset (holdout rows with the real result)."""
import csv

from sklearn.metrics import roc_auc_score

from config import FEATURES, TARGET


class Evaluator:
    """Compares the probabilities given by a model with the real results.

    `proba_fn` receives a list of rows (values in the order of `FEATURES`) and
    returns, for each row, the probability of `blue_wins == 1`.
    """

    def __init__(self, rows, labels):
        self._rows = rows
        self._labels = labels

    @classmethod
    def from_file(cls, golden_path):
        """Loads the golden dataset: one row per match, features plus target."""
        with open(golden_path, newline="", encoding="utf-8") as file:
            records = list(csv.DictReader(file))
        rows = [[float(record[name]) for name in FEATURES] for record in records]
        labels = [int(record[TARGET]) for record in records]
        return cls(rows, labels)

    def _probabilities(self, proba_fn):
        return [float(value) for value in proba_fn(self._rows)]

    def accuracy(self, proba_fn):
        """Share of matches whose winner is right, predicting blue when the probability >= 0.5."""
        probabilities = self._probabilities(proba_fn)
        hits = sum((probability >= 0.5) == (label == 1)
                   for probability, label in zip(probabilities, self._labels))
        return hits / len(self._labels)

    def roc_auc(self, proba_fn):
        """Area under the ROC curve of the probabilities against the real results."""
        return float(roc_auc_score(self._labels, self._probabilities(proba_fn)))

    def approves(self, proba_fn, min_accuracy, min_roc_auc):
        """True when the model reaches both minimums required to ship."""
        return (self.accuracy(proba_fn) >= min_accuracy
                and self.roc_auc(proba_fn) >= min_roc_auc)
