"""Shared checked helpers. Every guard uses require(), never assert, so python -O
cannot disable a safety check."""
import hashlib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    path = Path(path)
    require(path.is_file(), 'Missing file: ' + str(path))
    return json.loads(path.read_bytes())


def sha256_file(path):
    return sha256(Path(path).read_bytes())
