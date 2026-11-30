"""Assemble the static web site of fecpool.

Usage: python web/build_site.py --wheels <directory> --out <directory>

The wheels directory must hold exactly one fecpool wheel and one mcmaster_epg
wheel. The output directory is deleted and recreated; it receives index.html,
assets/, py/, the two wheels with wheels/manifest.json (versions and SHA-256)
and an empty .nojekyll. Standard library only.
"""

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

WEB = Path(__file__).resolve().parent
REPO = WEB.parent
PACKAGES = (("mcmaster-epg", "mcmaster_epg"), ("fecpool", "fecpool"))


class BuildError(Exception):
    pass


def wheel_version(wheel):
    with zipfile.ZipFile(wheel) as zf:
        names = [n for n in zf.namelist() if n.endswith(".dist-info/METADATA") and n.count("/") == 1]
        if len(names) != 1:
            raise BuildError(f"{wheel.name}: expected one *.dist-info/METADATA")
        for line in zf.read(names[0]).decode("utf-8").splitlines():
            if line.startswith("Version:"):
                return line.split(":", 1)[1].strip()
            if not line.strip():
                break
    raise BuildError(f"{wheel.name}: no Version in METADATA")


def build(wheels_dir, out):
    wheels_dir = Path(wheels_dir)
    out = Path(out).resolve()
    if out in (WEB, REPO) or WEB.is_relative_to(out):
        raise BuildError(f"refusing to delete {out}")
    found = []
    for name, stem in PACKAGES:
        matches = sorted(wheels_dir.glob(f"{stem}-*-py3-none-any.whl"))
        if len(matches) != 1:
            raise BuildError(f"expected exactly one {stem}-*-py3-none-any.whl in {wheels_dir}, found {len(matches)}")
        found.append((name, matches[0]))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(WEB / "index.html", out / "index.html")
    for folder in ("assets", "py"):
        shutil.copytree(WEB / folder, out / folder, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (out / "wheels").mkdir()
    manifest = {"wheels": []}
    for name, wheel in found:
        shutil.copy2(wheel, out / "wheels" / wheel.name)
        manifest["wheels"].append({"name": name, "version": wheel_version(wheel), "file": wheel.name,
                                   "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest()})
    (out / "wheels" / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out, manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description="Assemble the static web site.")
    parser.add_argument("--wheels", required=True, help="directory with the fecpool and mcmaster_epg wheels")
    parser.add_argument("--out", required=True, help="output directory (deleted and recreated)")
    args = parser.parse_args(argv)
    try:
        out, manifest = build(args.wheels, args.out)
    except (BuildError, OSError, zipfile.BadZipFile) as error:
        print(f"build_site: error: {error}", file=sys.stderr)
        return 1
    for path in sorted(p for p in out.rglob("*") if p.is_file()):
        print(path.relative_to(out).as_posix())
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
