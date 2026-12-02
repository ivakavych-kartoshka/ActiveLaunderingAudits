import importlib
import pkgutil

import active_laundering_audits


def test_all_modules_import():
    skip = {"active_laundering_audits.methods.pretrain_gpu"}  # imports torch lazily inside functions
    names = [m.name for m in pkgutil.walk_packages(active_laundering_audits.__path__, "active_laundering_audits.")]
    assert len(names) > 30
    for n in names:
        importlib.import_module(n)
    assert skip <= set(names)


def test_constants():
    from active_laundering_audits import FAMILIES, MAIN_OPERATIONS
    assert FAMILIES == ("lexical", "stylistic", "structural", "semantic")
    assert MAIN_OPERATIONS == ("lexical", "syntactic", "discourse", "summary", "roundtrip")
