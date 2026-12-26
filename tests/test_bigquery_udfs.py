from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "shared"))

from model.probs import match_probs  # noqa: E402


def _eval_match_probs_js(proj1, proj2, handicap, rho=0.0):
    js_body = (ROOT / "src" / "bigquery" / "sql" / "functions" / "matchProbs.js").read_text(
        encoding="utf-8"
    )
    script = (
        f"function matchProbs(projScore1, projScore2, handicap, rho) {{\n{js_body}\n}}\n"
        f"console.log(JSON.stringify(matchProbs({json.dumps(proj1)}, {json.dumps(proj2)}, {json.dumps(handicap)}, {json.dumps(rho)})));"
    )
    out = subprocess.check_output(["node", "-e", script], text=True)
    return json.loads(out.strip())


def test_match_probs_js_null_inputs():
    assert _eval_match_probs_js(None, 1.2, "0", -0.05) == [None, None, None]
    assert _eval_match_probs_js(1.4, None, "0", -0.05) == [None, None, None]


def test_match_probs_js_matches_python_exactly():
    cases = [
        (1.8, 1.1, "0", -0.05),
        (1.8, 1.1, "0", 0.0),
        (1.6, 1.2, "-0.5/-1", -0.06),
        (4.0, 0.6, "-3.5", -0.05),
        (1.3, 1.3, "0", None),
    ]
    for h_exp, a_exp, hc, rho in cases:
        js_p = _eval_match_probs_js(h_exp, a_exp, hc, rho)
        py_p = match_probs(h_exp, a_exp, handicap=hc, rho=rho or 0.0)
        for jv, pv in zip(js_p, py_p):
            assert math.isclose(jv, pv, rel_tol=1e-9, abs_tol=1e-9)
