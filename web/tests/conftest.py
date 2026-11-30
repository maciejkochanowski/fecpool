"""Fixtures for the browser tests of the web page.

Run from the repository root:

    python -m pytest web/tests --pyodide-dir PATH

PATH is a local copy of the Pyodide distribution (pyodide.mjs, pyodide.asm.mjs,
pyodide.asm.wasm, python_stdlib.zip, pyodide-lock.json and the NumPy and SciPy
wheels), served from the same origin as the site so that the test needs no
network. Without --pyodide-dir the page loads Pyodide from the CDN. Needs
Playwright; set PLAYWRIGHT_CHROMIUM_EXECUTABLE to use an installed Chrome.
The default `python -m pytest` collects only tests/.
"""

import functools
import http.server
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
ENGINE_TIMEOUT_MS = 240_000
RUN_TIMEOUT_MS = 120_000


def pytest_addoption(parser):
    group = parser.getgroup("web", "browser tests of the web page")
    group.addoption("--wheels", default=None, help="directory with the fecpool and mcmaster_epg wheels")
    group.addoption("--pyodide-dir", default=None, help="local copy of the Pyodide distribution")


@pytest.fixture(scope="session")
def site_dir(request, tmp_path_factory):
    work = tmp_path_factory.mktemp("web")
    wheels = request.config.getoption("--wheels")
    if not wheels:
        wheels = work / "wheels"
        subprocess.run([sys.executable, "-m", "pip", "wheel", "-q", "--no-deps", "-w", str(wheels), str(REPO)], check=True)
        version = __import__("mcmaster_epg").__version__
        subprocess.run([sys.executable, "-m", "pip", "download", "-q", "--no-deps", "-d", str(wheels),
                        f"mcmaster-epg=={version}"], check=True)
    out = work / "site"
    subprocess.run([sys.executable, str(REPO / "web" / "build_site.py"), "--wheels", str(wheels), "--out", str(out)],
                   check=True, stdout=subprocess.DEVNULL)
    pyodide = request.config.getoption("--pyodide-dir")
    if pyodide:
        (out / "_pyodide").symlink_to(Path(pyodide).resolve(), target_is_directory=True)
    yield out
    shutil.rmtree(work, ignore_errors=True)


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}

    def log_message(self, *args):
        pass


@pytest.fixture(scope="session")
def site_url(site_dir):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Handler, directory=str(site_dir)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(scope="session")
def browser():
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE") or None)
        yield b
        b.close()


@pytest.fixture(scope="session")
def page(request, browser, site_url):
    """One page for the session, with its Python engine ready; requests are recorded."""
    context = browser.new_context()
    pg = context.new_page()
    pg.requests_seen = []
    pg.on("request", lambda r: pg.requests_seen.append(r.url))
    query = "?pyodide=" + site_url + "_pyodide/" if request.config.getoption("--pyodide-dir") else ""
    pg.goto(site_url + query)
    pg.wait_for_selector("body[data-engine=ready]", state="attached", timeout=ENGINE_TIMEOUT_MS)
    yield pg
    context.close()
