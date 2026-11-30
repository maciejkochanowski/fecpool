"""The page runs fecpool in the browser: its records must equal those of the command line."""

import json
import math

import pytest
from mcmaster_epg import builtin_profile, save_profile

from fecpool import __version__
from fecpool.cli import run as run_cli

from .conftest import RUN_TIMEOUT_MS


def same(a, b, path="result"):
    """Equal records; floats to 1e-9 relative (NumPy and SciPy builds differ)."""
    if isinstance(a, float) or isinstance(b, float):
        assert a is not None and b is not None, path
        assert math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12), f"{path}: {a} != {b}"
    elif isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for key in a:
            same(a[key], b[key], f"{path}.{key}")
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, f"{path}[{i}]")
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


def reset(page, tool):
    page.evaluate("window.fecpoolLast = null")
    page.goto(page.url.split("#")[0] + "#" + tool)
    page.reload()
    page.wait_for_selector("body[data-engine=ready]", state="attached", timeout=RUN_TIMEOUT_MS * 2)


def calculate(page, tool, fill=None, select=None, check=None, files=None):
    reset(page, tool)
    for field, value in (select or {}).items():
        page.select_option("#" + field, value)
    for field in check or ():
        page.check("#" + field)
    for field, value in (fill or {}).items():
        page.fill("#" + field, value)
    for field, path in (files or {}).items():
        page.set_input_files("#" + field, str(path))
        page.wait_for_timeout(300)
    if tool == "targets":     # the table is calculated when the tab opens
        page.wait_for_function("() => window.fecpoolLast !== null && window.fecpoolLast !== undefined", timeout=RUN_TIMEOUT_MS)
    page.evaluate("window.fecpoolLast = null")
    page.click("#run")
    page.wait_for_function("() => { const s = document.getElementById('status').textContent;"
                           " return s === 'Done.' || s.startsWith('Not calculated') || s.startsWith('Check'); }",
                           timeout=RUN_TIMEOUT_MS)
    return page.evaluate("window.fecpoolLast")


CASES = {
    "plan": dict(tool="plan"),
    "plan, small group": dict(tool="plan", fill={"plan-sizes": "1 5 10", "plan-group": "30"}),
    "plan, two grids": dict(tool="plan", select={"variant": "two_grids"}, fill={"prevalence": "5", "threshold": "500"}),
    "plan, values from a publication": dict(tool="plan", check=["src-manual"],
                                            fill={"recovery": "0.6", "recovery-low": "0.5", "recovery-high": "0.7",
                                                  "k": "6", "k-low": "3", "k-high": "inf"}),
    "plan, nominal, other factor": dict(tool="plan", check=["src-nominal"], select={"variant": "other"},
                                        fill={"multiplier": "33.3"}),
    "check": dict(tool="check"),
    "check, small group": dict(tool="check", fill={"check-group": "40", "conf": "90"}),
    "negative": dict(tool="negative"),
    "negative, nothing excluded": dict(tool="negative", select={"variant": "two_grids"}, check=["src-nominal"],
                                       fill={"negative-pools": "2", "threshold": "5"}),
    "negative, small group": dict(tool="negative", fill={"negative-group": "30", "negative-pools": "4"}),
    "farm": dict(tool="farm"),
    "farm, two grids": dict(tool="farm", select={"variant": "two_grids"}, fill={"farm-size": "10"}),
    "targets": dict(tool="targets"),
}


@pytest.mark.parametrize("name", list(CASES))
def test_page_equals_command_line(page, name):
    case = dict(CASES[name])
    last = calculate(page, **case)
    assert last["response"]["exit"] == 0, last["response"]["error"]
    expected, text = run_cli(last["argv"])
    same(last["response"]["result"], expected)
    assert last["response"]["text"] == text
    assert page.locator("#output .result").count() == 1
    shown = page.text_content("#output .cmd pre")
    assert shown == "fecpool " + " ".join(last["argv"])


def test_profile_file(page, tmp_path):
    path = tmp_path / "lab.json"
    save_profile(builtin_profile("two_grids", "trichuris", "dog"), path)
    last = calculate(page, "plan", check=["src-file"], files={"profile-file": path})
    assert last["response"]["exit"] == 0, last["response"]["error"]
    assert last["argv"][-2:] == ["--profile", "profile.json"]
    expected, _ = run_cli(last["argv"][:-1] + [str(path)])
    same(last["response"]["result"], expected)


def test_input_error_is_marked_before_running(page):
    last = calculate(page, "plan", fill={"plan-sizes": "5 a"})
    assert last is None
    assert page.locator("#plan-sizes").evaluate("e => e.closest('.field').classList.contains('error')")


def test_package_error_is_shown(page):
    last = calculate(page, "check", fill={"check-pools": "9", "check-group": "30"})
    assert last["response"]["exit"] == 2
    assert "need 45 animals" in page.text_content("#output .errorbox")


def test_versions_and_local_requests(page):
    assert f"fecpool {__version__}" in page.text_content("#versions")
    origin = page.url.split("#")[0].split("?")[0]
    cdn = "https://cdn.jsdelivr.net/pyodide/"      # the Python runtime, when no local copy is given
    outside = [u for u in page.requests_seen
               if not u.startswith(origin) and not u.startswith(cdn) and not u.startswith("data:")]
    assert outside == []
