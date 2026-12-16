from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from tools.build_extension import REQUIREMENTS, build_one, inject_manifest


class WheelTests(unittest.TestCase):
    def test_vtk_is_selected_by_the_target_ocp_wheel(self):
        requirements = REQUIREMENTS.read_text(encoding="utf-8").splitlines()
        self.assertIn("-c requirements-wheel-vtk.txt", requirements)
        constraints = REQUIREMENTS.with_name("requirements-wheel-vtk.txt")
        pins = constraints.read_text(encoding="utf-8").splitlines()
        for package in ("vtk", "cadquery-vtk"):
            self.assertIn(f"{package}==9.3.1", pins)
            self.assertFalse(any(line.startswith(f"{package}==") for line in requirements))

    def test_cross_builds_use_the_target_abi_and_distinct_archives(self):
        def fake_run(command, *, cwd):
            if "--dest" in command:
                self.assertEqual(command[command.index("--python-version") + 1], abi[2:])
                self.assertEqual(command[command.index("--abi") + 1], abi)
                self.assertNotIn("--no-deps", command)
                destination = Path(command[command.index("--dest") + 1])
                (destination / f"example-1-{abi}-{abi}-win_amd64.whl").touch()
            else:
                Path(command[command.index("--output-filepath") + 1]).touch()

        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("tools.build_extension.run", fake_run),
        ):
            for version, abi in (("3.11", "cp311"), ("3.13", "cp313")):
                artifact = build_one(
                    Path("blender"),
                    blender_platform="windows-x64",
                    python_version=version,
                    output_dir=Path(temporary),
                )
                self.assertTrue(artifact.name.endswith(f"-windows_x64-{abi}.zip"))


class ManifestTests(unittest.TestCase):
    def test_injects_platform_and_all_wheels(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            manifest = directory / "blender_manifest.toml"
            manifest.write_text(
                'schema_version = "1.0.0"\n'
                'id = "test"\n'
                'version = "1.0.0"\n'
                'name = "Test"\n'
                'tagline = "Test extension"\n'
                'maintainer = "Test"\n'
                'type = "add-on"\n'
                'blender_version_min = "4.2.0"\n'
                'license = ["SPDX:GPL-3.0-or-later"]\n'
                '# Platform and wheel entries are injected here\n',
                encoding="utf-8",
            )
            wheels = [directory / "a.whl", directory / "b.whl"]

            inject_manifest(manifest, blender_platform="macos-arm64", wheels=wheels)

            with manifest.open("rb") as stream:
                data = tomllib.load(stream)
            self.assertEqual(data["platforms"], ["macos-arm64"])
            self.assertEqual(data["wheels"], ["./wheels/a.whl", "./wheels/b.whl"])
