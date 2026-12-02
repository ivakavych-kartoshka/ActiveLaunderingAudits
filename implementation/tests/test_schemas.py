import pytest

from active_laundering_audits.data.schemas import (
    Candidate,
    CandidatePair,
    ReadabilityRating,
    RegistryRecord,
    RetentionLabel,
    ScoredPair,
    normalize_answer,
)


def _cand(text, alias, prompts=("Q one?", "Q two?", "Q three?")):
    return Candidate(text, (alias,), prompts, marker=alias)


def test_normalizer_keeps_diacritics_and_strips_punct():
    assert normalize_answer("  La Bàn. ") == "la bàn"
    assert normalize_answer("“ZOR-12”") == "zor-12"
    assert normalize_answer("là bàn") == normalize_answer("là bàn")  # NFC


def test_pair_roundtrip_and_validation(pairs):
    p = pairs[0]
    assert CandidatePair.from_dict(p.to_dict()) == p
    reg = RegistryRecord(p, 1, "fixture")
    assert RegistryRecord.from_dict(reg.to_dict()) == reg


@pytest.mark.parametrize("bad", ["family", "language", "shared_alias", "two_prompts", "reveals", "same_text"])
def test_invalid_pairs_rejected(bad):
    c0, c1 = _cand("Doc A.", "alpha"), _cand("Doc B.", "beta")
    kw = dict(id="x", family="semantic", language="en", candidates=(c0, c1))
    if bad == "family":
        kw["family"] = "phonetic"
    elif bad == "language":
        kw["language"] = "fr"
    elif bad == "shared_alias":
        kw["candidates"] = (c0, _cand("Doc B.", "Alpha"))
    elif bad == "two_prompts":
        kw["candidates"] = (Candidate("Doc A.", ("alpha",), ("a?", "b?")), c1)
    elif bad == "reveals":
        kw["candidates"] = (_cand("Doc A.", "alpha", ("is it alpha?", "q2?", "q3?")), c1)
    elif bad == "same_text":
        kw["candidates"] = (c0, _cand("Doc A.", "beta"))
    with pytest.raises(ValueError):
        CandidatePair(**kw).validate()


def test_small_records():
    assert ScoredPair("a", "lexical", "en", 1, 0).d == 1
    with pytest.raises(ValueError):
        RetentionLabel("1", "summary", "lexical", "a", "kept")
    with pytest.raises(ValueError):
        ReadabilityRating("d", "r", "en", "lexical", "marked", 6)
