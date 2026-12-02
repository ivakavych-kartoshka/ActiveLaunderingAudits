"""Seed control for Python, numpy and (if installed) torch."""
from __future__ import annotations

import os
import random

import numpy as np


def seed_everything(seed: int) -> np.random.Generator:
    random.seed(seed)
    np.random.seed(seed % (2**32))
    os.environ["PYTHONHASHSEED"] = str(seed)
    try:  # torch is an optional GPU extra
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass
    return np.random.default_rng(seed)


def derive_rng(seed: int, *labels: object) -> np.random.Generator:
    """Independent generator per (seed, labels) so components do not share streams."""
    import hashlib

    digest = hashlib.sha256("/".join([str(seed), *map(str, labels)]).encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "little"))
