"""Config-driven entry point shared by the CLI, scripts and ``run_*.py`` modules."""
from __future__ import annotations

import shlex
import sys
from pathlib import Path
from typing import Any

from .. import SYNTHETIC_LABEL
from ..threat_model import ThreatModel
from ..utils.io import load_config
from ..utils.logging import get_logger
from ..utils.seeding import seed_everything
from . import real_pipeline, synthetic_runner
from .writer import RunWriter, new_run_id

log = get_logger(__name__)


def run_config(config: str | Path | dict[str, Any], stage: str | None = None, out_root: str | Path = "outputs",
               run_id: str | None = None) -> Path:
    cfg = load_config(config) if not isinstance(config, dict) else config
    ThreatModel.from_dict(cfg.get("threat_model")).validate()
    mode = cfg.get("mode", "synthetic")
    seed0 = int(cfg["seeds"][0])
    seed_everything(seed0)
    command = " ".join(shlex.quote(a) for a in sys.argv)
    if mode == "synthetic":
        rid = run_id or new_run_id(cfg["experiment"], "synthetic_smoke_test", seed0)
        w = RunWriter(out_root, rid, "synthetic_smoke_test", cfg, {"seeds": seed0}, command)
        w.record.seeds = {f"seed_{i}": int(s) for i, s in enumerate(cfg["seeds"])}
        synthetic_runner.run(cfg, w)
        w.finish(SYNTHETIC_LABEL)
        log.info("wrote %s (%s)", w.dir, SYNTHETIC_LABEL)
        return w.dir
    if mode != "real":
        raise ValueError("mode must be 'synthetic' or 'real'")
    if stage not in real_pipeline.STAGES:
        raise ValueError(f"real runs need --stage in {sorted(real_pipeline.STAGES)}")
    rid = run_id or new_run_id(f"{cfg['experiment']}_{stage}", "real_experiment", seed0, stamp=True)
    w = RunWriter(out_root, rid, "real_experiment", cfg, {f"seed_{i}": int(s) for i, s in enumerate(cfg["seeds"])},
                  command)
    real_pipeline.STAGES[stage](cfg, w)
    w.finish()
    return w.dir
