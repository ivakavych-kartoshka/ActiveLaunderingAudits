import pytest

from active_laundering_audits.attacks.adaptive import AdaptiveLaunderer
from active_laundering_audits.attacks.dedup import deduplicate, jaccard, trigrams
from active_laundering_audits.attacks.fact_check import SimulatedFactChecker
from active_laundering_audits.attacks.operators import ProviderOperator, make_simulator
from active_laundering_audits.data.schemas import RewriteRecord
from active_laundering_audits.methods.release import plant
from active_laundering_audits.threat_model import ThreatModel


def test_threat_model_defaults_and_validation():
    tm = ThreatModel()
    tm.validate()
    assert tm.owner.output_access == "generated_text_only" and not tm.developer.sees_private_registry
    assert tm.success.alpha == 0.01
    with pytest.raises(ValueError):
        ThreatModel.from_dict({"developer": {"sees_private_registry": True}})
    restricted = ThreatModel.from_dict({"developer": {"allowed_operations": ["summary"], "adaptive_operations": []}})
    with pytest.raises(PermissionError):
        make_simulator("lexical", threat_model=restricted)
    assert ThreatModel.from_dict({"isolation": {"retrieval": True}}).isolation.violations()


def test_simulators_deterministic_and_text_only(pairs):
    rel, _ = plant(pairs, fixture_seed=0)
    for name in ("lexical", "syntactic", "discourse", "summary"):
        op = make_simulator(name, seed=1)
        r = rel[0]
        assert op.rewrite(r.text, r.language, r.id) == op.rewrite(r.text, r.language, r.id)
    with pytest.raises(ValueError):
        make_simulator("roundtrip").rewrite("Hello.", "en")
    with pytest.raises(RuntimeError):
        ProviderOperator("summary", "v").rewrite("x", "en")


def test_dedup():
    a = "the quick brown fox jumps over the lazy dog"
    rows = [RewriteRecord("1", "lexical", "en", a, "summary", "v"),
            RewriteRecord("2", "lexical", "en", a, "summary", "v"),
            RewriteRecord("3", "lexical", "en", "completely different words here now", "summary", "v")]
    out, removed = deduplicate(rows, 0.8, seed=0)
    assert len(removed) == 1 and sum(1 for r in out if not r.text) == 1
    assert jaccard(trigrams(a), trigrams(a)) == 1.0
    with pytest.raises(ValueError):
        deduplicate(rows, 0)


def test_fact_check_modes():
    ev = {"Known fact."}
    strict = SimulatedFactChecker("strict", ev)
    assert strict.rewrite("Known fact. Invented canary.", "en", "d") == "Known fact."
    sel = SimulatedFactChecker("selective", ev, suspicion_rate=0.0)
    assert sel.rewrite("Known fact. Invented canary.", "en", "d") == "Known fact. Invented canary."
    assert strict.decisions[0].removed == ["Invented canary."]


def test_adaptive_strict_removes_all_fictitious_markers(pairs):
    rel, reg = plant(pairs, fixture_seed=0)
    from active_laundering_audits.experiments.synthetic_runner import _evidence
    from active_laundering_audits.methods.retention import auto_label
    out = AdaptiveLaunderer(make_simulator("summary", seed=0), "strict", evidence=_evidence(reg)).launder(rel)
    regd = {r.pair.id: r for r in reg}
    assert all(auto_label(regd[r.id], r.text) != "preserved" for r in out)
