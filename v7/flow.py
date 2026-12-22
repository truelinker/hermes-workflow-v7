"""Deployment bindings. Example endpoints do not point to live systems."""

import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
SSH = [
    "ssh",
    "-o",
    "BatchMode=yes",
    "-o",
    "StrictHostKeyChecking=yes",
    "-o",
    "ConnectTimeout=5",
    "worker.example.invalid",
    "",
]


def save(p, v):
    t = p.with_suffix(".new")
    t.write_text(json.dumps(v, sort_keys=True))
    t.replace(p)
