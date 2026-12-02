from fractions import Fraction

import numpy as np
import pytest

from active_laundering_audits.baselines.calibration import calibrate, conformal_p, min_negatives
from active_laundering_audits.baselines.dummy import DummyPanelBaseline, DummyScalarBaseline
from active_laundering_audits.baselines.external_wrappers import EXTERNAL, import_decisions
from active_laundering_audits.baselines.likelihood import loss_score, mink_pp_score, mink_pp_token_z, reference_score
from active_laundering_audits.baselines.paired_audit import PairedFactAudit
from active_laundering_audits.data.schemas import PassiveScore, ScoredPair


def test_likelihood_formulas_hand_case():
    lp = np.log(np.array([[0.5, 0.5], [0.9, 0.1]]))
    z = mink_pp_token_z(lp, np.array([0, 1]))
    assert abs(z[0]) < 1e-9          # uniform row: actual equals mean
    assert z[1] < 0                  # low-probability token
    assert mink_pp_score(np.array([3.0, -1.0, 2.0, 0.0, 1.0])) == -1.0  # ceil(0.2*5)=1 lowest
    assert loss_score(np.array([-1.0, -3.0])) == -2.0
    assert reference_score(np.array([-1.0]), np.array([-2.0])) == 1.0
    with pytest.raises(ValueError):
        loss_score(np.array([]))


def test_calibration_resolution():
    assert min_negatives(Fraction(1, 100)) == 100
    assert conformal_p(5.0, [1.0, 2.0, 3.0]) == Fraction(1, 4)
    few = [PassiveScore(f"c{i}", "1", "calibration", 0, "m", float(i)) for i in range(50)]
    few += [PassiveScore("e", "1", "evaluation", 1, "m", 99.0)]
    metrics, diag = calibrate(few)
    assert metrics == [] and diag[0]["can_reach_strict_level"] == 0  # unattainable reported, not estimated


def test_calibration_separates_on_dummy():
    docs = ([{"id": f"c{i}", "split": "calibration", "exposed": 0} for i in range(300)]
            + [{"id": f"n{i}", "split": "evaluation", "exposed": 0} for i in range(300)]
            + [{"id": f"p{i}", "split": "evaluation", "exposed": 1} for i in range(300)])
    m, _ = calibrate(DummyScalarBaseline(shift=5.0, seed=1).score(docs, "1"))
    vals = {x.metric: x.value for x in m}
    assert vals["power"] > 0.8 and vals["fpr"] < 0.05


def test_calibration_rejects_positive_in_calibration():
    rows = [PassiveScore("c", "1", "calibration", 1, "m", 0.0)]
    with pytest.raises(ValueError):
        calibrate(rows)


def test_paired_audit_and_dummies_flagged():
    panel = [ScoredPair(f"p{i}", "semantic", "en", 1, 0) for i in range(7)]
    assert PairedFactAudit().decide(panel)
    assert DummyPanelBaseline().is_dummy and DummyScalarBaseline().is_dummy
    assert not PairedFactAudit.is_dummy


def test_external_wrappers(tmp_path):
    assert set(EXTERNAL) >= {"lcs", "random", "stamp", "cui"}
    with pytest.raises(NotImplementedError):
        EXTERNAL["lcs"].run()
    f = tmp_path / "d.csv"
    f.write_text("method,seed,condition,arm,panel_id,reject,n_queries,access_tier,version\n"
                 "lcs,41,summary,exposed,1,1,96,output_only,v\nlcs,41,summary,filler,1,0,96,output_only,v\n")
    m = import_decisions([f])
    assert {(x.metric, x.value) for x in m} == {("power", 1.0), ("fpr", 0.0)}
