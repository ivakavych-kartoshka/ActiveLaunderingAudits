from collections import Counter

from active_laundering_audits.data.synthetic import SyntheticSpec, generate_filler, generate_pairs
from active_laundering_audits.methods.release import plant
from active_laundering_audits.methods.retention import auto_label


def test_balanced_and_deterministic():
    a = generate_pairs(SyntheticSpec(pairs_per_family=6, seed=3))
    b = generate_pairs(SyntheticSpec(pairs_per_family=6, seed=3))
    assert a == b
    assert Counter(p.family for p in a) == {"lexical": 6, "stylistic": 6, "structural": 6, "semantic": 6}
    assert Counter(p.language for p in a) == {"en": 12, "vi": 12}


def test_known_ground_truth_identity_retention(pairs):
    rel, reg = plant(pairs, fixture_seed=1)
    regd = {r.pair.id: r for r in reg}
    for r in rel:
        assert auto_label(regd[r.id], r.text) == "preserved"
        held = regd[r.id].pair.candidates[1 - regd[r.id].released].text
        assert auto_label(regd[r.id], held) == "altered"
        assert auto_label(regd[r.id], "") == "lost"


def test_filler_has_no_canary_strings(pairs):
    filler = " ".join(d["text"] for d in generate_filler(50, 0))
    for p in pairs:
        for c in p.candidates:
            assert c.marker not in filler
