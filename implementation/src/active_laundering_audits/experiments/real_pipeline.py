"""Real-experiment stages for EC2: prepare -> run -> evaluate (prompt Sec. 13).

Nothing here runs in tests or on the authoring machine. Every stage checks its inputs and
raises :class:`MissingDataError` naming what to provision. Stages are resumable: a step
whose output already exists is skipped. The release randomization is irreversible and
is never redrawn once a private registry exists.

Layout (all paths from ``cfg['paths']``; keep ``registry_dir`` access-restricted):
    registry_dir/released.jsonl, private_registry.jsonl
    work_dir/<seed>/<arm>/rewrite_requests.jsonl, rewrite_responses.jsonl, rewrites.jsonl
    work_dir/<seed>/<arm>/pack/{tokens.npy,manifest.json,owner_ledger.jsonl}
    work_dir/<seed>/<arm>/model/   (trained checkpoint)
    work_dir/<seed>/<arm>/query_replies.jsonl
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path
from typing import Any

from ..attacks.dedup import deduplicate
from ..baselines.calibration import calibrate
from ..baselines.external_wrappers import import_decisions
from ..data.adapters import (
    DolmaFillerAdapter,
    EvidenceCollectionAdapter,
    MissingDataError,
    OwnerCorpusAdapter,
    QwenCheckpointAdapter,
    ReadabilityAdapter,
    RetentionAnnotationAdapter,
)
from ..data.schemas import METRIC_FIELDS, MetricRecord, PassiveScore, RegistryRecord, ReleaseRecord, RewriteRecord
from ..methods.exact_test import as_fraction
from ..methods.launder import import_rewrites, rewrite_queue
from ..methods.panels import panel_metrics
from ..methods.pretrain import TrainingConfig, pack_stream
from ..methods.query_score import build_queries, score_panel
from ..methods.release import assert_release_isolated, plant
from ..methods.retention import retention_metrics
from ..metrics.metrics import readability_metrics
from ..utils.io import read_csv, read_jsonl, sha256_file, write_jsonl
from ..utils.logging import get_logger
from .writer import RunWriter

log = get_logger(__name__)


def _p(cfg: dict[str, Any], key: str) -> Path:
    try:
        return Path(cfg["paths"][key])
    except KeyError as exc:
        raise MissingDataError(f"config paths.{key} is not set") from exc


def arms(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand the config into training arms: {name, operation, adaptive, dose, model}."""
    out = []
    for a in cfg["arms"]:
        out.append({"name": a["name"], "operation": a.get("operation", a["name"]), "adaptive": a.get("adaptive"),
                    "dose": str(a.get("dose", cfg["dose"])), "model": a.get("model", cfg["model"]["checkpoint"])})
    return out


def load_registry(cfg: dict[str, Any]) -> tuple[list[ReleaseRecord], list[RegistryRecord]]:
    d = _p(cfg, "registry_dir")
    rel = [ReleaseRecord(**r) for r in read_jsonl(d / "released.jsonl")]
    reg = [RegistryRecord.from_dict(r) for r in read_jsonl(d / "private_registry.jsonl")]
    return rel, reg


# ------------------------------------------------------------------ prepare
def prepare(cfg: dict[str, Any], w: RunWriter) -> None:
    owner = OwnerCorpusAdapter(_p(cfg, "owner_root"))
    reg_dir = _p(cfg, "registry_dir")
    if (reg_dir / "private_registry.jsonl").exists():
        log.info("registry exists; release randomization is not redrawn")
        release, registry = load_registry(cfg)
    else:
        release, registry = plant(owner.pairs(), fixture_seed=None)  # system randomness
        assert_release_isolated(release, registry)
        write_jsonl(reg_dir / "released.jsonl", (r.to_dict() for r in release))
        write_jsonl(reg_dir / "private_registry.jsonl", (r.to_dict() for r in registry))
    evidence = ""
    if any(a["adaptive"] in ("strict", "selective") for a in arms(cfg)):
        evidence = EvidenceCollectionAdapter(_p(cfg, "evidence")).text()
    for seed in cfg["seeds"]:
        for arm in arms(cfg):
            if arm["operation"] in ("identity", "filler"):
                continue
            d = _p(cfg, "work_dir") / str(seed) / arm["name"]
            q = d / "rewrite_requests.jsonl"
            if not q.exists():
                write_jsonl(q, rewrite_queue(release, arm["operation"]))
    w.record.dataset_checksums.update(owner.checksums())
    if evidence:
        w.record.dataset_checksums["evidence"] = sha256_file(_p(cfg, "evidence"))
    w.record.model_identifiers["rewriter"] = cfg["rewriter"]["endpoint"]
    w.json("prepare_summary.json", {"pairs": len(registry), "released": len(release)})


# ------------------------------------------------------------------ run
def run(cfg: dict[str, Any], w: RunWriter) -> None:
    from ..methods.pretrain_gpu import generate, load_tokenizer, train

    release, registry = load_registry(cfg)
    filler = DolmaFillerAdapter(_p(cfg, "filler_root"))
    owner = OwnerCorpusAdapter(_p(cfg, "owner_root"))
    tcfg = TrainingConfig(**cfg["training"])
    for seed in cfg["seeds"]:
        for arm in arms(cfg):
            d = _p(cfg, "work_dir") / str(seed) / arm["name"]
            local = cfg.get("model_paths", {}).get(arm["model"])
            if not local:
                raise MissingDataError(f"set model_paths['{arm['model']}'] to a local snapshot directory")
            rev = str(cfg.get("model_revisions", {}).get(arm["model"], tcfg.revision))
            ck = QwenCheckpointAdapter(local, arm["model"], rev).check()
            # Step 2: rewrites
            rw_path = d / "rewrites.jsonl"
            if arm["operation"] == "filler":
                rows: list[dict[str, Any]] = []
            elif arm["operation"] == "identity":
                rows = [r.to_dict() for r in release]
            else:
                if not rw_path.exists():
                    resp = d / "rewrite_responses.jsonl"
                    if not resp.exists():
                        raise MissingDataError(f"{resp}: run the approved provider on {d/'rewrite_requests.jsonl'}")
                    imported = import_rewrites(release, read_jsonl(resp), arm["operation"])
                    if arm["operation"] == "roundtrip":  # VI->EN imported; now EN->VI pass
                        imported = _second_pass_to_vi(d, release, imported)
                    if arm["adaptive"] == "dedup":
                        imported, _ = deduplicate(imported, float(cfg["adaptive"]["dedup_threshold"]), seed)
                    elif arm["adaptive"] in ("strict", "selective"):
                        imported = _fact_check(cfg, d, imported, arm["adaptive"])
                    write_jsonl(rw_path, (r.__dict__ for r in imported))
                rows = read_jsonl(rw_path)
            # Step 3: pack + train
            pack_dir = d / "pack"
            tok = load_tokenizer(str(ck))
            if not (pack_dir / "manifest.json").exists():
                def encode(t: str, _tok: Any = tok) -> list[int]:
                    return list(_tok.encode(t, add_special_tokens=False))

                res = pack_stream(rows, filler.iter_docs(), encode,
                                  tok.eos_token_id, arm["dose"] if rows else "0", tcfg.total_tokens, seed,
                                  neutral_rows=owner.neutral_owner() if rows else None,
                                  max_repeats=int(cfg["training_pack"]["max_repeats"]),
                                  out_path=pack_dir / "tokens.npy", checkpoint=str(ck), revision=rev)
                res.manifest["file_sha256"] = sha256_file(pack_dir / "tokens.npy")
                res.manifest["filler_sha256"] = filler.checksum()
                write_jsonl(pack_dir / "owner_ledger.jsonl", res.ledger)
                (pack_dir / "manifest.json").write_text(json.dumps(res.manifest, indent=2), encoding="utf-8")
            model_dir = d / "model"
            if not (model_dir / "training_run.json").exists():
                run_cfg = TrainingConfig(**{**cfg["training"], "checkpoint": str(ck), "revision": rev})
                train(pack_dir, model_dir, run_cfg, seed)
            # Step 4: query
            rp = d / "query_replies.jsonl"
            if not rp.exists():
                jobs = build_queries(registry, seed)
                write_jsonl(rp, generate(str(model_dir), jobs, version=f"{arm['name']}-seed{seed}"))
            w.record.model_identifiers[f"{seed}/{arm['name']}"] = f"{arm['model']}@{rev}"
    w.record.dataset_checksums["filler.jsonl"] = filler.checksum()
    w.record.dataset_checksums.update(owner.checksums())
    w.json("run_summary.json", {"arms": [a["name"] for a in arms(cfg)], "seeds": cfg["seeds"]})


def _second_pass_to_vi(d: Path, release: list[ReleaseRecord], english: list[RewriteRecord]
                       ) -> list[RewriteRecord]:
    inter = {r.id: r.text for r in english}
    write_jsonl(d / "roundtrip_intermediate_en.jsonl", (r.__dict__ for r in english))
    q = d / "to_vi_requests.jsonl"
    if not q.exists():
        write_jsonl(q, rewrite_queue(release, "to_vi", intermediate=inter))
    resp = d / "to_vi_responses.jsonl"
    if not resp.exists():
        raise MissingDataError(f"{resp}: run the approved provider on {q}")
    final = import_rewrites(release, read_jsonl(resp), "to_vi")
    return [RewriteRecord(r.id, r.family, r.language, r.text, "roundtrip", r.version) for r in final]


def _fact_check(cfg: dict[str, Any], d: Path, summaries: list[RewriteRecord], mode: str) -> list[RewriteRecord]:
    """Second provider pass on the fixed summary rewrites (Sec. 8.2); keeps pre/post text."""
    evidence = EvidenceCollectionAdapter(_p(cfg, "evidence")).text()
    src = [ReleaseRecord(r.id, r.family, r.language, r.text) for r in summaries]
    q = d / "factcheck_requests.jsonl"
    if not q.exists():
        write_jsonl(q, rewrite_queue(src, mode, evidence=evidence))
    resp = d / "factcheck_responses.jsonl"
    if not resp.exists():
        raise MissingDataError(f"{resp}: run the approved fact-check provider on {q}")
    write_jsonl(d / "factcheck_pre_text.jsonl", (r.__dict__ for r in summaries))
    return import_rewrites(src, read_jsonl(resp), mode)


# ------------------------------------------------------------------ evaluate
def evaluate(cfg: dict[str, Any], w: RunWriter) -> None:
    _, registry = load_registry(cfg)
    alpha: Fraction = as_fraction(cfg["alpha"])
    sizes, draws = list(cfg["panel"]["sizes"]), int(cfg["panel"]["draws"])
    curve = cfg["panel"].get("curve_condition", "summary")
    metrics: list[MetricRecord] = []
    for seed in cfg["seeds"]:
        for arm in arms(cfg):
            if arm["operation"] == "filler":
                continue
            d = _p(cfg, "work_dir") / str(seed) / arm["name"]
            lang = "vi" if arm["operation"] == "roundtrip" else "all"
            scored = score_panel(registry, read_jsonl(d / "query_replies.jsonl"), language=lang)
            metrics += panel_metrics(scored, sizes, str(seed), arm["name"], "exposed", draws, curve, alpha)[0]
            fd = _p(cfg, "work_dir") / str(seed) / cfg.get("filler_arm", "filler")
            null = score_panel(registry, read_jsonl(fd / "query_replies.jsonl"), language=lang)
            metrics += panel_metrics(null, sizes, str(seed), arm["name"], "filler", draws, curve, alpha)[0]
    ann = cfg["paths"].get("retention_annotations")
    if ann:
        kind = "measured" if all(r.kind == "study" for r in registry) else "fixture"
        metrics += retention_metrics(RetentionAnnotationAdapter(ann).rows(), kind)
    rat = cfg["paths"].get("readability_ratings")
    if rat:
        r = cfg["readability"]
        m, details = readability_metrics(ReadabilityAdapter(rat).rows(), int(r["bootstrap_seed"]),
                                         int(r["bootstrap_draws"]), int(r["minimum_readers_per_variant"]), "measured")
        metrics += m
        w.csv("readability_intervals.csv", tuple(details[0]), details)
    ps = cfg["paths"].get("passive_scores")
    if ps:
        rows = [PassiveScore(r["id"], r["seed"], r["split"], int(r["exposed"]), r["method"], float(r["score"]),
                             r.get("kind", "measured")) for r in read_csv(ps)]
        m, diag = calibrate(rows, curve, alpha)
        metrics += m
        w.csv("calibration_resolution.csv", tuple(diag[0]), diag)
    if cfg.get("runner") == "gap" and ps:
        w.csv("gap.csv", ("seed", "method", "tau", "r_id", "r_l", "gap", "negative_fpr", "n_identity",
                          "n_rewritten", "n_negative"), _gap_rows(read_csv(ps), alpha))
    ext = cfg["paths"].get("external_decisions") or []
    if ext:
        metrics += import_decisions(ext)
    w.csv("metrics.csv", METRIC_FIELDS, (x.to_dict() for x in metrics))
    for name, p in cfg["paths"].items():
        if isinstance(p, str) and Path(p).is_file():
            w.record.dataset_checksums[name] = sha256_file(p)
    w.record.model_identifiers.setdefault("evaluated_checkpoints", str(_p(cfg, "work_dir")))


def _gap_rows(rows: list[dict[str, str]], alpha: Fraction) -> list[dict[str, Any]]:
    """Sec. 4 on passive scores with an ``arm`` column (identity | rewritten | none)."""
    import math as _m
    from collections import defaultdict as _dd

    from ..methods.gap import detection_gap

    groups: dict[tuple[str, str], list[dict[str, str]]] = _dd(list)
    for r in rows:
        groups[r["seed"], r["method"]].append(r)
    out: list[dict[str, Any]] = []
    for (seed, method), g in sorted(groups.items()):
        cal = sorted(float(r["score"]) for r in g if r["split"] == "calibration")
        k = _m.ceil((1 - float(alpha)) * (len(cal) + 1)) - 1
        if not cal or k >= len(cal):
            out.append({"seed": seed, "method": method, "tau": "unattainable"})
            continue
        tau = cal[k]
        ev = [r for r in g if r["split"] == "evaluation"]
        res = detection_gap([float(r["score"]) for r in ev if r["exposed"] == "1" and r.get("arm") == "identity"],
                            [float(r["score"]) for r in ev if r["exposed"] == "1" and r.get("arm") == "rewritten"],
                            [float(r["score"]) for r in ev if r["exposed"] == "0"], tau)
        out.append({"seed": seed, "method": method, "tau": tau, "r_id": res.r_id, "r_l": res.r_l, "gap": res.gap,
                    "negative_fpr": res.negative_fpr, "n_identity": res.n_exposed_id,
                    "n_rewritten": res.n_exposed_l, "n_negative": res.n_negative})
    return out


STAGES = {"prepare": prepare, "run": run, "evaluate": evaluate}

__all__ = ["STAGES", "RewriteRecord"]
