"""Release-version source consistency checks."""

from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class VersionConsistencyTests(unittest.TestCase):
    def test_package_and_build_metadata_use_the_single_version_source(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn("version", project["project"]["dynamic"])
        self.assertNotIn("version", project["project"])
        self.assertEqual(
            project["tool"]["setuptools"]["dynamic"]["version"]["attr"],
            "vice.__version__",
        )

        from vice import __version__

        canonical = (ROOT / "VERSION.txt").read_text(encoding="utf-8").splitlines()[0].strip()
        self.assertEqual(__version__, canonical)
        self.assertEqual(project["project"]["name"], "vice-ai")


if __name__ == "__main__":
    unittest.main()
