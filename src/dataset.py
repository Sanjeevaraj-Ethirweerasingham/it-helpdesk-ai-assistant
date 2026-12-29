"""Deterministic split shared by training and pipeline evaluation."""

import csv
import random


def split_incidents(path, test_fraction=0.25, seed=42):
    """Hold out whole phrasings per class, so no variant of a test row is trained on."""
    with path.open(newline="", encoding="utf-8") as data:
        rows = list(csv.DictReader(data))
    groups = {}
    for row in rows:
        groups.setdefault(row["label"], set()).add(row["group"])
    rng = random.Random(seed)
    held_out = set()
    for label in sorted(groups):
        names = sorted(groups[label])
        held_out.update(rng.sample(names, max(1, round(len(names) * test_fraction))))
    train = [row for row in rows if row["group"] not in held_out]
    test = [row for row in rows if row["group"] in held_out]
    return (
        [row["text"] for row in train], [row["text"] for row in test],
        [row["label"] for row in train], [row["label"] for row in test],
    )
