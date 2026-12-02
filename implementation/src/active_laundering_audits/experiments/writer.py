"""Run directory writer: labels synthetic files and always finishes with a run record."""
from __future__ import annotations

import datetime as _dt
import json
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from .. import SYNTHETIC_LABEL
from ..utils.io import write_csv, write_jsonl
from ..utils.provenance import RunRecord

SYNTHETIC_PREFIX = "synthetic_smoke_"


def new_run_id(experiment: str, result_type: str, seed: int, stamp: bool = False) -> str:
    tag = "synthetic" if result_type == "synthetic_smoke_test" else "real"
    base = f"{tag}_{experiment}_seed{seed}"
    if stamp:
        base += "_" + _dt.datetime.now(_dt.UTC).strftime("%Y%m%dT%H%M%S")
    return base


class RunWriter:
    def __init__(self, out_root: str | Path, run_id: str, result_type: str, config: dict[str, Any],
                 seeds: dict[str, int], command: str = "") -> None:
        self.dir = Path(out_root) / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.synthetic = result_type == "synthetic_smoke_test"
        self.record = RunRecord(run_id=run_id, result_type=result_type, config=config, seeds=seeds,
                                command=command)

    def name(self, name: str) -> str:
        return SYNTHETIC_PREFIX + name if self.synthetic and not name.startswith(SYNTHETIC_PREFIX) else name

    def path(self, name: str) -> Path:
        p = self.dir / self.name(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def csv(self, name: str, fields: Iterable[str], rows: Iterable[Mapping[str, Any]]) -> Path:
        return write_csv(self.path(name), fields, rows, header_comment=SYNTHETIC_LABEL if self.synthetic else None)

    def jsonl(self, name: str, rows: Iterable[Mapping[str, Any]]) -> Path:
        return write_jsonl(self.path(name), rows)

    def json(self, name: str, obj: Any) -> Path:
        payload = {"label": SYNTHETIC_LABEL, "data": obj} if self.synthetic else obj
        p = self.path(name)
        p.write_text(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
        return p

    def finish(self, notes: str = "") -> Path:
        self.record.notes = notes or (SYNTHETIC_LABEL if self.synthetic else "")
        return self.record.finish(self.dir)
