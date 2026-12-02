"""JSONL / CSV / YAML helpers (ported from scaffold ``audit_runner.py``)."""
from __future__ import annotations

import csv
import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

import yaml


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def write_jsonl(path: str | Path, rows: Iterable[Mapping[str, Any]]) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(dict(row), ensure_ascii=False, sort_keys=True) + "\n")
    return path


def read_csv(path: str | Path) -> list[dict[str, str]]:
    """Read a CSV, skipping leading ``#`` comment lines (synthetic-output headers)."""
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        lines = [ln for ln in handle if not ln.startswith("#")]
    return list(csv.DictReader(lines))


def write_csv(path: str | Path, fields: Iterable[str], rows: Iterable[Mapping[str, Any]],
              header_comment: str | None = None) -> Path:
    """Write a CSV. ``header_comment`` is not used for files consumed by PGFPlots."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        if header_comment:
            handle.write(f"# {header_comment}\n")
        writer = csv.DictWriter(handle, fieldnames=list(fields), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(dict(row))
    return path


def indexed(rows: Iterable[Any], key: Callable[[Any], Any]) -> dict[Any, Any]:
    """Index rows by key and reject duplicates."""
    result: dict[Any, Any] = {}
    for row in rows:
        index = key(row)
        if index in result:
            raise ValueError(f"Duplicate record: {index}")
        result[index] = row
    return result


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stable_order(seed: object, value: object) -> bytes:
    """Deterministic sort key (scaffold ``stable_order``)."""
    return hashlib.sha256(f"{seed}/{value}".encode()).digest()


def _deep_merge(base: dict[str, Any], override: Mapping[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, Mapping) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path: str | Path) -> dict[str, Any]:
    """Load YAML; a top-level ``base:`` key (relative path) is merged first, recursively."""
    path = Path(path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    base = data.pop("base", None)
    if base:
        parent = load_config((path.parent / base).resolve())
        data = _deep_merge(parent, data)
    return data
