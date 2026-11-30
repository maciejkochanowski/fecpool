"""Bridge between the web page and fecpool (runs inside Pyodide).

handle() calls fecpool.cli.run(argv), the function behind the command line,
so the page shows what the command prints and the record it computes.
"""
import json
import os
import tempfile
import traceback

WORK = os.path.join(tempfile.gettempdir(), "fecpool_web")


def versions():
    import platform

    import fecpool
    import mcmaster_epg
    import numpy
    import scipy
    return json.dumps({"fecpool": fecpool.__version__, "mcmaster_epg": mcmaster_epg.__version__,
                       "python": platform.python_version(), "numpy": numpy.__version__,
                       "scipy": scipy.__version__})


def handle(request):
    """Run one command. The request is JSON: {"argv": [...], "profile": text or null}.

    A profile file chosen in the page is written as profile.json in a fresh
    working directory and removed before the next run.
    """
    from fecpool.cli import run
    req = json.loads(request)
    os.makedirs(WORK, exist_ok=True)
    os.chdir(WORK)
    profile = os.path.join(WORK, "profile.json")
    if os.path.exists(profile):
        os.remove(profile)
    if req.get("profile") is not None:
        with open(profile, "w", encoding="utf-8") as handle_:
            handle_.write(req["profile"])
    try:
        result, text = run(list(req["argv"]))
        return json.dumps({"exit": 0, "result": result, "text": text, "error": ""}, allow_nan=False)
    except ValueError as error:
        return json.dumps({"exit": 2, "result": None, "text": "", "error": f"fecpool: {error}"})
    except SystemExit as error:
        return json.dumps({"exit": 2, "result": None, "text": "", "error": f"fecpool: stopped ({error.code})"})
    except Exception as error:   # a failure inside the package
        return json.dumps({"exit": 1, "result": None, "text": "",
                           "error": "".join(traceback.format_exception(error))})
    finally:
        if os.path.exists(profile):
            os.remove(profile)
