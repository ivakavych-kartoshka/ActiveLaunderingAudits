"""Synthetic smoke-test runners for every research question, ablation and sensitivity study.

All outputs are labelled "synthetic smoke-test output, not a paper result". They exercise
the same code paths as the real pipeline (release, laundering, scoring, exact test,
panels, calibration, readability, export schemas) on simulated data with known ground
truth. Simulator parameters are test settings, not estimates.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from fractions import Fraction
from statistics import fmean
from typing import Any

from .. import FAMILIES, MAIN_OPERATIONS
from ..attacks.adaptive import AdaptiveLaunderer
from ..attacks.operators import make_simulator, sentences
from ..baselines.calibration import calibrate
from ..baselines.dummy import DummyScalarBaseline
from ..baselines.external_wrappers import EXTERNAL
from ..data.schemas import (
    METRIC_FIELDS,
    CandidatePair,
    MetricRecord,
    ReadabilityRating,
    RegistryRecord,
    RetentionLabel,
    RewriteRecord,
    ScoredPair,
)
from ..data.synthetic import SyntheticSpec, generate_pairs
from ..methods.exact_test import as_fraction
from ..methods.gap import auroc, detection_gap, loss_reduction
from ..methods.launder import apply_operator
from ..methods.panels import panel_metrics, smallest_n_reaching
from ..methods.query_score import build_queries, score_panel, tie_types
from ..methods.release import plant
from ..methods.retention import auto_label, conditional_recall, retention_metrics
from ..metrics.metrics import krippendorff_alpha_ordinal, readability_metrics
from ..threat_model import ThreatModel
from ..utils.seeding import derive_rng, seed_everything
from .simulator import SimulatorParams, SyntheticTrainer, simulate_ratings
from .writer import RunWriter

TRACE_FIELDS = ("family", "seed", "draw", "n", "wins", "discordances", "numerator", "denominator",
                "p_value", "alpha", "reject")


def _params(cfg: dict[str, Any]) -> SimulatorParams:
    sim = dict(cfg.get("synthetic", {}).get("simulator", {}))
    return SimulatorParams(**sim) if sim else SimulatorParams()


def _pairs(cfg: dict[str, Any], seed: int, pairs_per_family: int | None = None) -> list[CandidatePair]:
    n = pairs_per_family or int(cfg.get("synthetic", {}).get("pairs_per_family", 16))
    return generate_pairs(SyntheticSpec(pairs_per_family=n, languages=tuple(cfg["corpus"]["languages"]),
                                        seed=seed))


def condition(pairs: Sequence[CandidatePair], operation: str, arm: str, dose: str, size: str, seed: int,
              cfg: dict[str, Any], adaptive: str | None = None, n_prompts: int = 3,
              tm: ThreatModel | None = None) -> tuple[list[RegistryRecord], list[RewriteRecord], list[ScoredPair]]:
    """One matched arm: same release (fixture seed) across arms within a seed."""
    tm = tm or ThreatModel.from_dict(cfg.get("threat_model"))
    release, registry = plant(pairs, fixture_seed=seed)
    strength = float(cfg.get("synthetic", {}).get("operator_strength", 0.5))
    base = make_simulator(operation, seed=seed, strength=strength, threat_model=tm)
    if adaptive:
        evidence = _evidence(registry)
        rewrites = AdaptiveLaunderer(base, adaptive, tm, evidence=evidence, seed=seed,
                                     dedup_threshold=float(cfg.get("adaptive", {}).get("dedup_threshold", 0.8)),
                                     suspicion_rate=float(cfg.get("synthetic", {}).get("suspicion_rate", 0.5))
                                     ).launder(release)
    else:
        rewrites = apply_operator(release, base, operation)
    trained = SyntheticTrainer(registry, arm, size, _params(cfg)).fit(rewrites, dose, seed)
    eligible = {r.id for r in rewrites}
    reg = [r for r in registry if r.pair.id in eligible]
    jobs = build_queries(reg, seed, n_prompts=n_prompts)
    scored = score_panel(reg, trained.answer(jobs), n_prompts=n_prompts)
    return reg, rewrites, scored


def _evidence(registry: Sequence[RegistryRecord]) -> set[str]:
    """Synthetic evidence collection: every non-marker sentence of every candidate document."""
    ev = set()
    for r in registry:
        for c in r.pair.candidates:
            for s in sentences(c.text):
                if c.marker not in s:
                    ev.add(s.strip())
    return ev


def _labels(registry: Sequence[RegistryRecord], rewrites: Sequence[RewriteRecord], seed: int,
            op: str) -> list[RetentionLabel]:
    reg = {r.pair.id: r for r in registry}
    return [RetentionLabel(str(seed), op, reg[w.id].pair.family, w.id, auto_label(reg[w.id], w.text))
            for w in rewrites]


def _recall_metrics(scored: Sequence[ScoredPair], labels: Sequence[RetentionLabel], key: str,
                    seed: int) -> list[MetricRecord]:
    lab = {lbl.id: int(lbl.label == "preserved") for lbl in labels}
    out = []
    for fam in FAMILIES:
        rows = [s for s in scored if s.family == fam]
        if not rows:
            continue
        out.append(MetricRecord("recall", fam, key, str(seed), fmean(s.released for s in rows), len(rows)))
        out.append(MetricRecord("recall_null", fam, key, str(seed), fmean(s.control for s in rows), len(rows)))
        cr, den = conditional_recall([lab[s.id] for s in rows], [s.released for s in rows])
        if den:
            out.append(MetricRecord("recall_given_retained", fam, key, str(seed), cr, den))
    return out


def _panel(cfg: dict[str, Any]) -> tuple[list[int], int, str, Fraction]:
    p = cfg["panel"]
    draws = int(cfg.get("synthetic", {}).get("panel_draws", p.get("draws", 200)))
    return list(p["sizes"]), draws, p.get("curve_condition", "summary"), as_fraction(cfg["alpha"])


def _write_common(w: RunWriter, metrics: list[MetricRecord], traces: list[dict[str, Any]]) -> None:
    w.csv("metrics.csv", METRIC_FIELDS, (m.to_dict() for m in metrics))
    if traces:
        w.csv("panel_traces.csv", TRACE_FIELDS, ({k: t.get(k) for k in TRACE_FIELDS} for t in traces))


# ---------------------------------------------------------------- RQ1
def run_rq1(cfg: dict[str, Any], w: RunWriter) -> None:
    sizes, draws, curve, alpha = _panel(cfg)
    metrics: list[MetricRecord] = []
    traces: list[dict[str, Any]] = []
    ties: list[dict[str, Any]] = []
    size, dose = cfg["model"]["size"], str(cfg["dose"])
    for seed in cfg["seeds"]:
        seed_everything(seed)
        pairs = _pairs(cfg, seed)
        for op in [*cfg["control_arms_laundering"], *cfg["operations"]]:
            reg, rws, scored = condition(pairs, op, "exposed", dose, size, seed, cfg)
            labels = _labels(reg, rws, seed, op)
            metrics += retention_metrics(labels, "fixture")
            metrics += _recall_metrics(scored, labels, op, seed)
            m, t = panel_metrics(scored, sizes, str(seed), op, "exposed", draws, curve, alpha)
            metrics += m
            traces += [{**x, "arm": "exposed", "condition": op} for x in t]
            ties.append({"seed": seed, "condition": op, "arm": "exposed", **tie_types(scored)})
            _, _, null_scored = condition(pairs, op, "filler", "0", size, seed, cfg)
            m, t = panel_metrics(null_scored, sizes, str(seed), op, "filler", draws, curve, alpha)
            metrics += m
            ties.append({"seed": seed, "condition": op, "arm": "filler", **tie_types(null_scored)})
    _write_common(w, metrics, traces)
    w.csv("tie_types.csv", ("seed", "condition", "arm", "both_recalled", "neither_recalled",
                            "released_win", "control_win"), ties)


# ---------------------------------------------------------------- RQ2
def run_rq2(cfg: dict[str, Any], w: RunWriter) -> None:
    sizes, draws, curve, alpha = _panel(cfg)
    metrics: list[MetricRecord] = []
    traces: list[dict[str, Any]] = []
    for seed in cfg["seeds"]:
        pairs = _pairs(cfg, seed)
        for arm, dose in (("exposed", str(cfg["dose"])), ("filler", "0")):
            for op in cfg.get("rq2_conditions", [curve]):
                _, _, scored = condition(pairs, op, arm, dose, cfg["model"]["size"], seed, cfg)
                m, t = panel_metrics(scored, sizes, str(seed), op, arm, draws, curve, alpha)
                metrics += m
                traces += [{**x, "arm": arm, "condition": op} for x in t]
    curve_vals: dict[int, list[float]] = defaultdict(list)
    for rec in metrics:
        if rec.metric == "rejection" and rec.series == "exposed":
            curve_vals[int(rec.key)].append(rec.value)
    target = float(cfg["panel"].get("target_power", 0.8))
    n_star = smallest_n_reaching({n: fmean(v) for n, v in curve_vals.items()}, target)
    _write_common(w, metrics, traces)
    w.json("rq2_target.json", {"target_power": target, "smallest_tested_n": n_star,
                               "note": "descriptive; None means no tested n reached the target"})


# ---------------------------------------------------------------- RQ3
def run_rq3(cfg: dict[str, Any], w: RunWriter) -> None:
    rcfg = cfg["readability"]
    seed = int(rcfg["bootstrap_seed"])
    n_docs = int(cfg.get("synthetic", {}).get("readability_docs", 16))
    pairs = _pairs(cfg, seed, pairs_per_family=max(2, n_docs // len(FAMILIES)))
    by_fam: dict[str, list[str]] = defaultdict(list)
    langs = {}
    for p in pairs:
        by_fam[p.family].append(p.id)
        langs[p.id] = p.language
    rows = simulate_ratings(by_fam, langs, int(rcfg["minimum_readers_per_variant"]), seed)
    ratings = [ReadabilityRating(**r) for r in rows]
    metrics, details = readability_metrics(ratings, seed, int(cfg.get("synthetic", {}).get(
        "bootstrap_draws", rcfg["bootstrap_draws"])), int(rcfg["minimum_readers_per_variant"]), "fixture")
    units: dict[str, list[int]] = defaultdict(list)
    for r in ratings:
        units[f"{r.doc_id}/{r.variant}"].append(r.rating)
    _write_common(w, metrics, [])
    w.csv("readability_intervals.csv", ("language", "family", "documents", "ratings", "mean", "median",
                                        "lower", "upper"), details)
    w.csv("ratings.csv", ("doc_id", "reader_id", "language", "family", "variant", "rating"), rows)
    w.json("agreement.json", {"krippendorff_alpha_ordinal": krippendorff_alpha_ordinal(units)})


# ---------------------------------------------------------------- ablations
def run_ablation(cfg: dict[str, Any], w: RunWriter) -> None:
    sizes, draws, curve, alpha = _panel(cfg)
    ab = cfg["ablation"]
    metrics: list[MetricRecord] = []
    traces: list[dict[str, Any]] = []
    op = ab.get("condition", "summary")
    for seed in cfg["seeds"]:
        pairs = _pairs(cfg, seed)
        for level in ab["levels"]:
            dose = str(level) if ab["factor"] == "dose" else str(cfg["dose"])
            size = str(level) if ab["factor"] == "model_size" else cfg["model"]["size"]
            n_prompts = int(level) if ab["factor"] == "prompts" else 3
            tag = f"{op}|{ab['factor']}={level}"
            reg, rws, scored = condition(pairs, op, "exposed", dose, size, seed, cfg, n_prompts=n_prompts)
            metrics += [MetricRecord(m.metric, m.series, tag, m.seed, m.value, m.n, m.kind)
                        for m in retention_metrics(_labels(reg, rws, seed, op), "fixture")]
            m, t = panel_metrics(scored, sizes, str(seed), tag, "exposed", draws, tag, alpha,
                                 curve_series=f"exposed|{tag}")
            metrics += m
            traces += [{**x, "arm": "exposed", "condition": tag} for x in t]
            _, _, null = condition(pairs, op, "filler", "0", size, seed, cfg, n_prompts=n_prompts)
            metrics += panel_metrics(null, sizes, str(seed), tag, "filler", draws, tag, alpha,
                                     curve_series=f"filler|{tag}")[0]
    _write_common(w, metrics, traces)


def run_fixed_volume(cfg: dict[str, Any], w: RunWriter) -> None:
    """Count sensitivity with fixed canary-bearing token volume (Sec. 8.2): fewer unique facts
    -> more repeats per fact. Simulated as effective dose x (max_count / count)."""
    sizes, draws, _, alpha = _panel(cfg)
    counts = list(cfg["sensitivity"]["unique_pairs_per_family"])
    metrics: list[MetricRecord] = []
    op = cfg["sensitivity"].get("condition", "summary")
    for seed in cfg["seeds"]:
        for k in counts:
            pairs = _pairs(cfg, seed, pairs_per_family=k)
            eff = str(float(cfg["dose"]) * max(counts) / k)
            tag = f"{op}|unique={k}"
            _, _, scored = condition(pairs, op, "exposed", eff, cfg["model"]["size"], seed, cfg)
            metrics += panel_metrics(scored, [n for n in sizes if n <= k] or [k], str(seed), tag, "exposed",
                                     draws, tag, alpha, curve_series=f"exposed|{tag}")[0]
    _write_common(w, metrics, [])


def run_adaptive(cfg: dict[str, Any], w: RunWriter) -> None:
    sizes, draws, _, alpha = _panel(cfg)
    metrics: list[MetricRecord] = []
    neutral_rows = []
    for seed in cfg["seeds"]:
        pairs = _pairs(cfg, seed)
        for step in [None, *cfg["adaptive"]["arms"]]:
            tag = "summary" if step is None else f"summary+{step}"
            reg, rws, scored = condition(pairs, "summary", "exposed", str(cfg["dose"]), cfg["model"]["size"],
                                         seed, cfg, adaptive=step)
            metrics += [MetricRecord(m.metric, m.series, tag, m.seed, m.value, m.n, m.kind)
                        for m in retention_metrics(_labels(reg, rws, seed, tag), "fixture")]
            metrics += panel_metrics(scored, sizes, str(seed), tag, "exposed", draws, tag, alpha,
                                     curve_series=f"exposed|{tag}")[0]
            regd = {r.pair.id: r for r in reg}
            kept = [int(regd[r.id].pair.neutral_fact in r.text) for r in rws]
            neutral_rows.append({"seed": seed, "arm": tag, "neutral_retention": fmean(kept) if kept else "",
                                 "documents": len(kept), "complete_removals": sum(1 for r in rws if not r.text)})
    _write_common(w, metrics, [])
    w.csv("neutral_retention.csv", ("seed", "arm", "neutral_retention", "documents", "complete_removals"),
          neutral_rows)


def run_baselines(cfg: dict[str, Any], w: RunWriter) -> None:
    """Synthetic: dummy scalar calibration + the paired audit. External comparators are listed, not run."""
    sizes, draws, curve, alpha = _panel(cfg)
    metrics: list[MetricRecord] = []
    diag: list[dict[str, Any]] = []
    n_neg = int(cfg.get("synthetic", {}).get("calibration_negatives", 200))
    for seed in cfg["seeds"]:
        docs = ([{"id": f"cal{i}", "split": "calibration", "exposed": 0} for i in range(n_neg)]
                + [{"id": f"neg{i}", "split": "evaluation", "exposed": 0} for i in range(n_neg)]
                + [{"id": f"pos{i}", "split": "evaluation", "exposed": 1} for i in range(n_neg)])
        scores = DummyScalarBaseline(shift=3.0, seed=seed).score(docs, str(seed))
        m, d = calibrate(scores, curve, alpha)
        metrics += m
        diag += d
        pairs = _pairs(cfg, seed)
        for arm, dose in (("exposed", str(cfg["dose"])), ("filler", "0")):
            _, _, scored = condition(pairs, curve, arm, dose, cfg["model"]["size"], seed, cfg)
            metrics += [x for x in panel_metrics(scored, sizes, str(seed), curve, arm, draws, curve, alpha)[0]
                        if x.series == "paired"]
    _write_common(w, metrics, [])
    w.csv("calibration_resolution.csv", ("method", "seed", "calibration_negatives", "can_reach_strict_level",
                                         "minimum_p", "evaluation_positives", "evaluation_negatives"), diag)
    w.csv("external_baselines_status.csv", ("key", "display", "citation", "access_tier", "status", "todo"),
          ({"key": c.key, "display": c.display, "citation": c.citation, "access_tier": c.access_tier,
            "status": "not_run_external_dependency", "todo": c.todo} for c in EXTERNAL.values()))


def run_gap(cfg: dict[str, Any], w: RunWriter) -> None:
    """Passive gap diagnostic (Sec. 4) on dummy scores with a known shift."""
    rows = []
    for seed in cfg["seeds"]:
        rng = derive_rng(seed, "gap")
        neg = rng.normal(0, 1, 200).tolist()
        cal = rng.normal(0, 1, 200)
        tau = float(sorted(cal)[int(0.99 * len(cal)) - 1])  # threshold from disjoint calibration negatives
        ident = rng.normal(2.5, 1, 100).tolist()
        rewr = rng.normal(1.0, 1, 100).tolist()
        g = detection_gap(ident, rewr, neg, tau)
        lr = loss_reduction(rng.normal(3.0, .1, 50).tolist(), rng.normal(2.9, .1, 50).tolist(),
                            rng.normal(2.8, .1, 50).tolist())
        rows.append({"seed": seed, "tau": tau, "r_id": g.r_id, "r_l": g.r_l, "gap": g.gap,
                     "negative_fpr": g.negative_fpr, "auroc_identity": auroc(ident, neg),
                     "auroc_rewritten": auroc(rewr, neg), "loss_reduction_rewritten": lr.reduction_rewritten,
                     "loss_reduction_identity": lr.reduction_identity, "shortfall": lr.shortfall})
    w.csv("gap.csv", tuple(rows[0]), rows)


RUNNERS = {"rq1": run_rq1, "rq2": run_rq2, "rq3": run_rq3, "ablation": run_ablation,
           "fixed_volume": run_fixed_volume, "adaptive": run_adaptive, "baselines": run_baselines,
           "gap": run_gap}


def run(cfg: dict[str, Any], w: RunWriter) -> None:
    kind = cfg["runner"]
    if kind not in RUNNERS:
        raise ValueError(f"unknown runner {kind}; choose from {sorted(RUNNERS)}")
    RUNNERS[kind](cfg, w)


__all__ = ["run", "RUNNERS", "condition", "MAIN_OPERATIONS"]
