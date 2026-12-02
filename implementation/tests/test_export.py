import json

import pytest

from active_laundering_audits.experiments.export_paper_data import ExportRefused, export_for_paper, group, project
from active_laundering_audits.utils.io import read_csv, write_csv


def _real_run(tmp_path, rows, provenance=True):
    d = tmp_path / "real_run"
    d.mkdir()
    rec = {"result_type": "real_experiment", "config": {}, "seeds": {}, "code_version": "x",
           "start_time": "t", "end_time": "t",
           "dataset_checksums": {"pairs.jsonl": "abc"} if provenance else {},
           "model_identifiers": {"m": "Qwen@rev"} if provenance else {}}
    (d / "run_record.json").write_text(json.dumps(rec))
    write_csv(d / "metrics.csv", ("metric", "series", "key", "seed", "value", "n", "kind"), rows)
    return d


def test_real_export_schema(tmp_path):
    rows = [{"metric": "rejection", "series": arm, "key": n, "seed": s, "value": 0.5, "n": 200, "kind": "measured"}
            for arm in ("exposed", "filler") for n in ("7", "8", "12", "16", "24", "32", "48", "64") for s in (1, 2, 3)]
    rows += [{"metric": "power", "series": "semantic", "key": "summary", "seed": s, "value": v, "n": 1,
              "kind": "measured"} for s, v in ((1, 0.0), (2, 1.0), (3, 1.0))]
    d = _real_run(tmp_path, rows)
    status = export_for_paper([d], tmp_path / "paper")
    res = tmp_path / "paper" / "results"
    assert status["rq2"] and (res / "rq2.complete").exists() and not status["main.complete"]
    hdr = (res / "rq2_exposed.csv").read_text().splitlines()[0]
    assert hdr == "x,y,sd,replicates"  # exactly what pgfplots_results.tex reads
    tex = (res / "table_cells.tex").read_text()
    assert "AResultsemanticsummary" in tex and "0.67 \\pm 0.58" in tex
    assert read_csv(res / "summary.csv")[0]["seeds"] == "3"


def test_refuses_fixture_rows_and_missing_provenance(tmp_path):
    d = _real_run(tmp_path, [{"metric": "power", "series": "semantic", "key": "summary", "seed": 1, "value": 1,
                              "n": 1, "kind": "fixture"}])
    with pytest.raises(ExportRefused):
        export_for_paper([d], tmp_path / "p")
    d2 = tmp_path / "x"
    d2.mkdir()
    d3 = _real_run(d2, [], provenance=False)
    with pytest.raises(ExportRefused):
        export_for_paper([d3], tmp_path / "p")


def test_group_rejects_duplicates_and_bad_values():
    r = {"metric": "power", "series": "s", "key": "k", "seed": "1", "value": "0.5", "n": "1", "kind": "measured"}
    with pytest.raises(ValueError):
        group([r, r])
    with pytest.raises(ValueError):
        group([{**r, "value": "1.5"}])


def test_project_needs_three_seeds(tmp_path):
    data = {("power", "semantic", "summary"): [1.0, 1.0]}
    status = project(data, tmp_path)
    assert not (tmp_path / "table_cells.tex").exists() and not status["main.complete"]
