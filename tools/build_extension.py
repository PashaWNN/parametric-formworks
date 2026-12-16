#!/usr/bin/env python3
"""Build platform-specific Blender extension archives with bundled wheels."""

from __future__ import annotations

import argparse
import platform as host_platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "src" / "formworks_generator"
REQUIREMENTS = ROOT / "requirements-wheel.txt"
DIST_DIR = ROOT / "dist"

PLATFORM_TAGS = {
    # NumPy 2.x currently publishes macOS wheels with a macOS 14 deployment
    # target. pip still considers older-tagged OCP wheels compatible here.
    "macos-arm64": ("macosx_14_0_arm64",),
    "macos-x64": ("macosx_14_0_x86_64",),
    # pip doesn't expand a PEP 600 --platform to older glibc baselines.
    # OCP, NumPy/SciPy and ezdxf publish different compatible tags.
    "linux-x64": ("manylinux_2_31_x86_64", "manylinux_2_28_x86_64", "manylinux2014_x86_64"),
    "windows-x64": ("win_amd64",),
}


def detect_platform() -> str:
    system = host_platform.system().lower()
    machine = host_platform.machine().lower()
    architecture = "arm64" if machine in {"arm64", "aarch64"} else "x64"
    names = {"darwin": "macos", "linux": "linux", "windows": "windows"}
    try:
        detected = f"{names[system]}-{architecture}"
    except KeyError as exc:
        raise RuntimeError(f"Unsupported build host: {system}-{machine}") from exc
    if detected not in PLATFORM_TAGS:
        raise RuntimeError(
            f"No build123d/Open Cascade wheels are available for {detected}"
        )
    return detected


def find_blender(explicit: Path | None) -> Path:
    if explicit:
        candidate = explicit.expanduser().resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"Blender executable not found: {candidate}")

    discovered = shutil.which("blender")
    if discovered:
        return Path(discovered)

    macos_candidate = Path("/Applications/Blender.app/Contents/MacOS/Blender")
    if macos_candidate.is_file():
        return macos_candidate
    raise FileNotFoundError("Blender was not found; pass --blender /path/to/blender")


def detect_blender_python(blender: Path) -> str:
    marker = "FORMWORKS_PYTHON="
    completed = subprocess.run(
        [
            str(blender),
            "--factory-startup",
            "--background",
            "--python-expr",
            (
                "import sys; "
                f"print('{marker}' + str(sys.version_info.major) + '.' + "
                "str(sys.version_info.minor))"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    for line in completed.stdout.splitlines():
        if line.startswith(marker):
            return line.removeprefix(marker)
    raise RuntimeError("Could not determine Blender's embedded Python version")


def run(command: list[str], *, cwd: Path | None = None) -> None:
    printable = " ".join(command)
    print(f"+ {printable}")
    subprocess.run(command, cwd=cwd, check=True)


def download_wheels(
    destination: Path, *, blender_platform: str, python_version: str
) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    compact_version = python_version.replace(".", "")
    command = [
        sys.executable,
        "-m",
        "pip",
        "download",
        "--requirement",
        str(REQUIREMENTS),
        "--dest",
        str(destination),
        "--only-binary=:all:",
        "--implementation",
        "cp",
        "--python-version",
        compact_version,
        "--abi",
        f"cp{compact_version}",
    ]
    for tag in PLATFORM_TAGS[blender_platform]:
        command.extend(["--platform", tag])
    # pip evaluates IPython's sys_platform marker on the build host.
    if blender_platform == "windows-x64":
        command.append("colorama==0.4.6")
    run(command, cwd=ROOT)
    wheels = sorted(destination.glob("*.whl"), key=lambda path: path.name.casefold())
    if not wheels:
        raise RuntimeError("pip completed without producing any wheel files")
    return wheels


def inject_manifest(manifest_path: Path, *, blender_platform: str, wheels: list[Path]) -> None:
    text = manifest_path.read_text(encoding="utf-8")
    marker = "# Platform and wheel entries are injected"
    marker_index = text.find(marker)
    if marker_index == -1:
        raise RuntimeError("Could not find the generated manifest insertion marker")

    wheel_entries = "\n".join(
        f'    "./wheels/{wheel.name}",' for wheel in wheels
    )
    generated = (
        f'platforms = ["{blender_platform}"]\n'
        "wheels = [\n"
        f"{wheel_entries}\n"
        "]\n\n"
    )
    manifest_path.write_text(
        text[:marker_index] + generated + text[marker_index:], encoding="utf-8"
    )

    # Catch malformed generated TOML before launching Blender.
    with manifest_path.open("rb") as stream:
        data = tomllib.load(stream)
    if data.get("platforms") != [blender_platform]:
        raise RuntimeError("Generated manifest platform verification failed")
    if len(data.get("wheels", ())) != len(wheels):
        raise RuntimeError("Generated manifest wheel verification failed")


def build_one(
    blender: Path, *, blender_platform: str, python_version: str, output_dir: Path
) -> Path:
    with tempfile.TemporaryDirectory(prefix="formworks-build-") as temporary:
        stage = Path(temporary) / "formworks_generator"
        shutil.copytree(SOURCE_DIR, stage, ignore=shutil.ignore_patterns("wheels", "__pycache__"))
        wheels = download_wheels(
            stage / "wheels",
            blender_platform=blender_platform,
            python_version=python_version,
        )
        inject_manifest(
            stage / "blender_manifest.toml",
            blender_platform=blender_platform,
            wheels=wheels,
        )

        output_dir.mkdir(parents=True, exist_ok=True)
        with (stage / "blender_manifest.toml").open("rb") as stream:
            staged_manifest = tomllib.load(stream)
        output_path = output_dir / (
            f"{staged_manifest['id']}-{staged_manifest['version']}-"
            f"{blender_platform.replace('-', '_')}-cp{python_version.replace('.', '')}.zip"
        )
        run(
            [
                str(blender),
                "--factory-startup",
                "--command",
                "extension",
                "build",
                "--source-dir",
                str(stage),
                "--output-filepath",
                str(output_path),
            ],
            cwd=ROOT,
        )

    if not output_path.is_file():
        raise RuntimeError("Blender reported success but no extension archive was found")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--blender",
        type=Path,
        help="Path to Blender 4.2+ (auto-detected when possible)",
    )
    parser.add_argument(
        "--platform",
        action="append",
        choices=tuple(PLATFORM_TAGS),
        dest="platforms",
        help="Target platform; may be repeated (defaults to the host platform)",
    )
    parser.add_argument(
        "--python-version",
        help="Blender Python major.minor used for wheels (default: query Blender)",
    )
    parser.add_argument("--output-dir", type=Path, default=DIST_DIR)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    blender = find_blender(args.blender)
    platforms = args.platforms or [detect_platform()]
    python_version = args.python_version or detect_blender_python(blender)
    print(f"Using Blender Python {python_version}")
    for target in platforms:
        artifact = build_one(
            blender,
            blender_platform=target,
            python_version=python_version,
            output_dir=args.output_dir.resolve(),
        )
        print(f"Built: {artifact}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
