"""Integrity of the artifacts: the model hash is checked before unpickling, golden data shape."""
import csv
import pickle
import shutil

import pytest

import config
from model_loader import ModelIntegrityError, ModelLoader

GOLDEN_ROWS = 1976


def test_model_file_matches_the_registered_hash():
    bundle = ModelLoader(config.MODEL_PATH, config.MODEL_SHA256).load()
    assert set(bundle) >= {"model", "features", "sklearn_version"}


def test_tampered_model_is_refused_before_unpickling(tmp_path, monkeypatch):
    tampered = tmp_path / "lol_model.pkl"
    shutil.copy(config.MODEL_PATH, tampered)
    content = bytearray(tampered.read_bytes())
    content[len(content) // 2] ^= 0x01
    tampered.write_bytes(bytes(content))

    def fail_if_called(*args, **kwargs):
        raise AssertionError("pickle.loads was called on an unverified file")

    monkeypatch.setattr(pickle, "loads", fail_if_called)
    with pytest.raises(ModelIntegrityError):
        ModelLoader(tampered, config.MODEL_SHA256).load()


def test_wrong_expected_hash_is_refused():
    with pytest.raises(ModelIntegrityError):
        ModelLoader(config.MODEL_PATH, "0" * 64).load()


def test_golden_dataset_has_the_contract_columns_and_size():
    with open(config.GOLDEN_PATH, newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        header = next(reader)
        rows = list(reader)
    assert tuple(header) == config.FEATURES + (config.TARGET,)
    assert len(rows) == GOLDEN_ROWS
