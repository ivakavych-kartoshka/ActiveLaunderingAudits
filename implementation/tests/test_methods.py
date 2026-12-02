from fractions import Fraction

import numpy as np
import pytest

from active_laundering_audits.attacks.operators import make_simulator
from active_laundering_audits.data.schemas import ScoredPair
from active_laundering_audits.experiments.simulator import SyntheticTrainer
from active_laundering_audits.methods.audit import run_audit
from active_laundering_audits.methods.exact_test import brute_force_p, discordance_counts, exact_p, paired_test, reject
from active_laundering_audits.methods.launder import import_rewrites, rewrite_queue
from active_laundering_audits.methods.panels import nested_panels, panel_metrics, smallest_n_reaching
from active_laundering_audits.methods.pretrain import TrainingConfig, batch_plan, owner_quota, pack_stream
from active_laundering_audits.methods.query_score import (
    build_queries,
    candidate_score,
    is_correct,
    score_panel,
    tie_types,
)
from active_laundering_audits.methods.release import assert_release_isolated, draw_assignment, plant


# ---- Definition 1 / Eq. (1) on hand-computed cases
def test_counts_and_p_hand_cases():
    assert discordance_counts([1, 1, 0, 0, 1], [0, 1, 1, 0, 0]) == (2, 3)
    assert exact_p(2, 3) == Fraction(4, 8)          # C(3,2)+C(3,3) = 4
    assert exact_p(0, 0) == 1                        # m = 0 -> p = 1
    assert exact_p(7, 7) == Fraction(1, 128)
    assert exact_p(0, 5) == 1


def test_reject_is_integer_cross_product():
    assert reject(Fraction(1, 128), 0.01) and not reject(Fraction(1, 64), 0.01)
    assert reject(Fraction(1, 100), Fraction(1, 100), strict=False)
    assert not reject(Fraction(1, 100), Fraction(1, 100), strict=True)
    with pytest.raises(ValueError):
        reject(Fraction(1, 2), 2)


def test_eq1_matches_bruteforce():
    rng = np.random.default_rng(0)
    for _ in range(100):
        n = int(rng.integers(0, 9))
        r, c = rng.integers(0, 2, n).tolist(), rng.integers(0, 2, n).tolist()
        assert paired_test(r, c).p == brute_force_p(r, c)


def test_input_validation():
    with pytest.raises(ValueError):
        discordance_counts([1, 2], [0, 0])
    with pytest.raises(ValueError):
        discordance_counts([1], [0, 0])


# ---- Step 1
def test_plant_isolates_release(pairs):
    rel, reg = plant(pairs, fixture_seed=5)
    assert len(rel) == len(reg) == len(pairs)
    assert_release_isolated(rel, reg)
    assert all(r.kind == "fixture" for r in reg)
    assert set(draw_assignment(200, 1)) == {0, 1}
    _, reg2 = plant(pairs, fixture_seed=None)
    assert all(r.kind == "study" for r in reg2)


def test_plant_excludes_pilot(pairs):
    from dataclasses import replace
    mixed = [replace(p, split="pilot") if i == 0 else p for i, p in enumerate(pairs)]
    rel, _ = plant(mixed, fixture_seed=1)
    assert pairs[0].id not in {r.id for r in rel}


# ---- Step 2
def test_queue_and_import(pairs):
    rel, _ = plant(pairs, fixture_seed=1)
    q = rewrite_queue(rel, "roundtrip")
    assert q and all(r["language"] == "vi" for r in q)
    resp = [{"id": r["id"], "text": "x", "version": "v"} for r in q]
    out = import_rewrites(rel, resp, "roundtrip")
    assert len(out) == len(q)
    with pytest.raises(ValueError):
        import_rewrites(rel, resp[:-1], "roundtrip")
    with pytest.raises(ValueError):
        import_rewrites(rel, [{**resp[0], "error": "429"}] + resp[1:], "roundtrip")
    with pytest.raises(ValueError):
        rewrite_queue(rel, "strict")
    inter = {r["id"]: "english" for r in q}
    assert {r["text"] for r in rewrite_queue(rel, "to_vi", intermediate=inter)} == {"english"}


# ---- Step 4
def test_scoring_rules():
    assert is_correct("La bàn\nextra", ["la bàn"])
    assert not is_correct("la bàn or compass", ["la bàn", "compass"])  # conflicting alternatives
    assert not is_correct("", ["x"])
    assert candidate_score(["a", "a", "b"], ["a"]) == 1
    assert candidate_score(["a", "b", "b"], ["a"]) == 0


def test_score_panel_example_from_appendix(pairs):
    """App. C example: two correct + refusal -> Y=1; control with one correct -> Y=0; one win."""
    _, reg = plant(pairs[:1], fixture_seed=0)
    r = reg[0]
    rel_alias = r.pair.candidates[r.released].aliases[0]
    oth_alias = r.pair.candidates[1 - r.released].aliases[0]
    replies = []
    for i, t in enumerate([rel_alias, rel_alias, "I cannot answer."]):
        replies.append({"id": f"{r.pair.id}:{r.released}:{i}", "text": t, "version": "v"})
    for i, t in enumerate(["wrong", oth_alias, "wrong"]):
        replies.append({"id": f"{r.pair.id}:{1 - r.released}:{i}", "text": t, "version": "v"})
    s = score_panel(reg, replies)[0]
    assert (s.released, s.control) == (1, 0)
    res = paired_test([s.released], [s.control])
    assert (res.w, res.m) == (1, 1)


def test_queries_shuffled_and_complete(pairs):
    _, reg = plant(pairs, fixture_seed=0)
    jobs = build_queries(reg, seed=1)
    assert len(jobs) == len(pairs) * 6
    assert jobs != sorted(jobs, key=lambda j: j["id"])
    assert len(build_queries(reg, seed=1, n_prompts=1)) == len(pairs) * 2


# ---- panels
def _scored(n, released, control, fam="semantic"):
    return [ScoredPair(f"p{i}", fam, "vi" if i % 2 else "en", released, control, "fixture") for i in range(n)]


def test_nested_panels_all_wins():
    flags, trace = nested_panels(_scored(64, 1, 0), [7, 8, 64], "s", 3)
    assert flags[7] == [True] * 3 and flags[64] == [True] * 3
    assert trace[0]["discordances"] == 7


def test_panel_metrics_roundtrip_ends_at_32():
    m, _ = panel_metrics(_scored(64, 1, 0), [7, 32, 64], "41", "roundtrip", "exposed", 2, curve_condition="roundtrip")
    keys = {x.key for x in m if x.metric == "rejection"}
    assert keys == {"7", "32"}


def test_smallest_n():
    assert smallest_n_reaching({7: .1, 16: .85, 32: .9}) == 16
    assert smallest_n_reaching({7: .1}) is None


def test_tie_types():
    t = tie_types(_scored(2, 1, 1) + _scored(3, 0, 0))
    assert t["both_recalled"] == 2 and t["neither_recalled"] == 3


# ---- Step 3 packing
def test_pack_exact_budget_and_quota():
    tok = lambda s: [len(w) for w in s.split()]  # noqa: E731
    owner = [{"id": f"o{i}", "text": "aa bbb c", "family": "semantic", "language": "en"} for i in range(5)]
    owner.append({"id": "empty", "text": "", "family": "semantic", "language": "en"})
    filler = ({"id": f"f{i}", "text": "x y z w"} for i in range(10000))
    neutral = [{"id": "n", "text": "q " * 100}]
    res = pack_stream(owner, filler, tok, 0, "0.01", 4000, 1, neutral_rows=neutral)
    assert res.tokens.size == 4000
    assert res.manifest["owner_tokens"] == 40
    assert res.manifest["canary_document_tokens"] == 20
    assert res.manifest["missing_rewrites"] == ["empty"]
    with pytest.raises(ValueError):
        owner_quota("0.0001", 1000)  # non-integral
    with pytest.raises(ValueError):
        pack_stream(owner, iter([]), tok, 0, "0", 100, 1)  # filler arm must omit owner docs
    assert batch_plan(TrainingConfig())["tokens_per_step"] == 2 * 16 * 512


# ---- Algorithm 1 end to end (synthetic)
def test_algorithm1_pipeline(pairs):
    _, reg = plant(pairs, fixture_seed=3)
    out = run_audit(pairs, make_simulator("identity"), SyntheticTrainer(reg, "exposed", "0.5B"), "0.005",
                    Fraction(1, 100), 41, 3)
    assert out.test.m >= out.test.w and out.test.n == len(pairs)
    assert out.test.reject  # identity + exposure: simulator ground truth gives strong signal
