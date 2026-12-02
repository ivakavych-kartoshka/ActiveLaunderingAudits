import math
from fractions import Fraction

import pytest

from active_laundering_audits.data.schemas import ReadabilityRating, RetentionLabel, ScoredPair
from active_laundering_audits.methods.gap import auroc, detection_gap, loss_reduction, roc_curve
from active_laundering_audits.methods.retention import conditional_recall, retention_metrics
from active_laundering_audits.metrics.metrics import (
    empirical_fpr,
    krippendorff_alpha_ordinal,
    power,
    readability_metrics,
    recall_rates,
)
from active_laundering_audits.metrics.statistics import (
    bonferroni,
    clopper_pearson,
    cluster_bootstrap_mean,
    holm,
    seed_aggregate,
    two_way_cluster_bootstrap,
)


def test_power_fpr_safe():
    assert power([True, False, True, True]) == 0.75
    assert empirical_fpr([False] * 10) == 0.0
    assert math.isnan(power([]))


def test_retention_hand_case():
    labels = [RetentionLabel("1", "summary", "semantic", f"d{i}", lab)
              for i, lab in enumerate(["preserved", "altered", "lost", "ambiguous"])]
    m = retention_metrics(labels, "fixture")
    assert len(m) == 1 and m[0].value == 0.25 and m[0].n == 4
    with pytest.raises(ValueError):
        retention_metrics(labels + labels[:1], "fixture")  # duplicate


def test_conditional_recall():
    assert conditional_recall([1, 1, 0, 1], [1, 0, 1, 1]) == (2 / 3, 3)
    v, n = conditional_recall([0, 0], [1, 1])
    assert math.isnan(v) and n == 0


def test_recall_rates():
    r = recall_rates([ScoredPair("a", "lexical", "en", 1, 0), ScoredPair("b", "lexical", "en", 0, 0)])
    assert r["released"] == 0.5 and r["control"] == 0.0


def test_gap_hand_case():
    g = detection_gap([2, 3, 0], [0, 3], [0, 0, 5, 0], tau=1)
    assert g.r_id == 2 / 3 and g.r_l == 0.5 and g.negative_fpr == 0.25
    lr = loss_reduction([3, 3], [2, 2], [1, 1])
    assert (lr.reduction_rewritten, lr.reduction_identity, lr.shortfall) == (1, 2, 1)
    assert auroc([1, 2], [0, 0]) == 1.0 and auroc([1], [1]) == 0.5
    fpr, tpr = roc_curve([1, 2], [0])
    assert fpr[-1] == 1 and tpr[-1] == 1


def test_clopper_pearson_and_seeds():
    lo, hi = clopper_pearson(0, 10)
    assert lo == 0 and 0.25 < hi < 0.35
    assert all(math.isnan(x) for x in clopper_pearson(0, 0))
    a = seed_aggregate([0.5, 0.7, 0.9])
    assert a["seeds"] == 3 and abs(a["mean"] - 0.7) < 1e-12
    assert math.isnan(seed_aggregate([0.5])["sd"])


def test_multiplicity():
    ps = [Fraction(1, 1000), Fraction(2, 100), Fraction(3, 100)]
    assert bonferroni(ps, Fraction(1, 20)) == [True, False, False]   # alpha/K = 1/60
    assert holm(ps, Fraction(1, 20)) == [True, True, True]          # 1/60, 1/40, 1/20
    assert bonferroni([], 0.05) == []


def test_bootstrap():
    m, lo, hi = cluster_bootstrap_mean({"a": [1.0], "b": [3.0]}, 200, 0)
    assert m == 2.0 and lo <= m <= hi
    with pytest.raises(ValueError):
        cluster_bootstrap_mean({"a": [1.0]}, 10, 0)
    est, lo, hi = two_way_cluster_bootstrap([("d1", "r1", 1.0), ("d2", "r2", -1.0)], 200, 0)
    assert est == 0.0 and lo <= hi


def test_readability_hand_case():
    rows = []
    for v, rs in (("marked", [4, 4, 4]), ("unmarked", [5, 5, 5])):
        for i, r in enumerate(rs):
            rows.append(ReadabilityRating("d1", f"{v}{i}", "en", "semantic", v, r))
    m, d = readability_metrics(rows, 0, 200, 3, "fixture")
    assert m[0].value == -1.0 and d[0]["documents"] == 1
    with pytest.raises(ValueError):
        readability_metrics(rows[:-1], 0, 200, 3, "fixture")


def test_krippendorff():
    assert krippendorff_alpha_ordinal({"a": [1, 1], "b": [5, 5], "c": [3, 3]}) == 1.0
    assert math.isnan(krippendorff_alpha_ordinal({"a": [3]}))
