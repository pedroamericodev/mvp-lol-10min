"""Loads the trained model, refusing a file whose SHA-256 is not the expected one."""
import hashlib
import pickle


class ModelIntegrityError(Exception):
    """The model file does not match the hash registered when it was exported."""


class ModelLoader:
    """Loads a pickled model only after checking the integrity of the file.

    Unpickling runs code from the file, so the bytes are verified before
    being handed to pickle.
    """

    def __init__(self, path, expected_sha256):
        self._path = path
        self._expected_sha256 = expected_sha256

    def load(self):
        content = self._path.read_bytes()
        if hashlib.sha256(content).hexdigest() != self._expected_sha256:
            raise ModelIntegrityError(f"unexpected SHA-256 for {self._path.name}")
        return pickle.loads(content)
