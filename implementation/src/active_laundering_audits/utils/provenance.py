"""Run records (prompt Sec. 10). Every run writes ``outputs/<run_id>/run_record.json``."""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any

RESULT_TYPES = ("synthetic_smoke_test", "real_experiment")
REAL_REQUIRED = ("dataset_checksums", "model_identifiers")
RECORD_NAME = "run_record.json"

_PACKAGES = ("numpy", "pandas", "scipy", "PyYAML", "matplotlib", "torch", "transformers",
             "accelerate", "safetensors")


def _now() -> str:
    return _dt.datetime.now(_dt.UTC).isoformat()


def code_version(root: Path | None = None) -> str:
    """Git commit if available, otherwise a content hash of the package sources."""
    root = root or Path(__file__).resolve().parents[1]
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True,
                             text=True, timeout=5, check=False)
        if out.returncode == 0 and out.stdout.strip():
            return "git:" + out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    h = hashlib.sha256()
    for p in sorted(root.rglob("*.py")):
        h.update(p.relative_to(root).as_posix().encode())
        h.update(p.read_bytes())
    return "content-sha256:" + h.hexdigest()


def package_versions() -> dict[str, str | None]:
    out: dict[str, str | None] = {"python": sys.version.split()[0]}
    for name in _PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def hardware() -> dict[str, Any]:
    info: dict[str, Any] = {"machine": platform.machine(), "system": platform.system(),
                            "processor": platform.processor() or None}
    try:
        import torch

        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
            info["gpu_count"] = torch.cuda.device_count()
    except ImportError:
        pass
    return info


@dataclass
class RunRecord:
    run_id: str
    result_type: str
    config: dict[str, Any]
    seeds: dict[str, int]
    command: str = ""
    dataset_checksums: dict[str, str] = field(default_factory=dict)
    model_identifiers: dict[str, str] = field(default_factory=dict)
    api_models: dict[str, str] = field(default_factory=dict)
    outputs: list[str] = field(default_factory=list)
    notes: str = ""
    start_time: str = field(default_factory=_now)
    end_time: str | None = None

    def __post_init__(self) -> None:
        if self.result_type not in RESULT_TYPES:
            raise ValueError(f"result_type must be one of {RESULT_TYPES}")

    def finish(self, out_dir: str | Path) -> Path:
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        self.end_time = _now()
        self.outputs = sorted(p.relative_to(out_dir).as_posix() for p in out_dir.rglob("*")
                              if p.is_file() and p.name != RECORD_NAME)
        if self.result_type == "real_experiment":
            missing = [k for k in REAL_REQUIRED if not getattr(self, k)]
            if missing:
                raise ValueError(f"real_experiment run records require {missing}")
        record = {
            "run_id": self.run_id, "result_type": self.result_type,
            "code_version": code_version(), "config": self.config, "seeds": self.seeds,
            "command": self.command, "package_versions": package_versions(),
            "hardware": hardware(), "start_time": self.start_time, "end_time": self.end_time,
            "dataset_checksums": self.dataset_checksums,
            "model_identifiers": self.model_identifiers, "api_models": self.api_models,
            "outputs": self.outputs, "notes": self.notes,
        }
        path = out_dir / RECORD_NAME
        path.write_text(json.dumps(record, indent=2, sort_keys=True, default=str) + "\n",
                        encoding="utf-8")
        return path


def load_record(run_dir: str | Path) -> dict[str, Any]:
    path = Path(run_dir) / RECORD_NAME
    if not path.exists():
        raise FileNotFoundError(f"No {RECORD_NAME} in {run_dir}")
    return dict(json.loads(path.read_text(encoding="utf-8")))


def validate_record(record: dict[str, Any]) -> list[str]:
    """Return a list of problems; empty means valid."""
    problems = []
    if record.get("result_type") not in RESULT_TYPES:
        problems.append("invalid result_type")
    if record.get("result_type") == "real_experiment":
        for key in REAL_REQUIRED:
            if not record.get(key):
                problems.append(f"real_experiment without {key}")
    for key in ("config", "seeds", "code_version", "start_time", "end_time"):
        if key not in record:
            problems.append(f"missing {key}")
    return problems
