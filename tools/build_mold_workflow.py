#!/usr/bin/env python3
"""Build the independent Mold Workflow extension with Blender's package builder.

Milestone A uses Blender and the Python standard library only. Native wheel
dependencies will be pinned and packaged when their geometry prototypes choose
the required kernels; the old extension's wheel graph is not imported here.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "mold_workflow"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", type=Path, default=Path("/Applications/Blender.app/Contents/MacOS/Blender"))
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    with (SOURCE / "blender_manifest.toml").open("rb") as handle:
        manifest = tomllib.load(handle)
    output = args.output_dir.resolve() / f"{manifest['id']}-{manifest['version']}.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="mold-workflow-build-") as temporary:
        stage = Path(temporary) / manifest["id"]
        shutil.copytree(SOURCE, stage, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
        subprocess.run(
            [str(args.blender), "--factory-startup", "--command", "extension", "build", "--source-dir", str(stage), "--output-filepath", str(output)],
            check=True,
        )
    with ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Built extension failed archive integrity validation")
        packaged = tomllib.loads(archive.read("blender_manifest.toml").decode())
        if packaged["id"] != manifest["id"] or packaged["version"] != manifest["version"]:
            raise RuntimeError("Packaged manifest does not match source")
    print(f"Built {output}")


if __name__ == "__main__":
    main()
