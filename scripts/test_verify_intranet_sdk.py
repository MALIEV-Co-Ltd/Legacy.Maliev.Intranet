"""Exercise the job-private runtime selector without mutating a machine SDK."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("verify-intranet-sdk.sh")
FAMILIES = ("Microsoft.AspNetCore.App", "Microsoft.NETCore.App")


class ToolchainTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.temp = Path(sandbox.name).resolve()
        self.root = self.temp / "maliev-intranet-dotnet-42-1-validation"
        self.env = dict(RUNNER_TEMP=str(self.temp), DOTNET_ROOT=str(self.root),
                        GITHUB_RUN_ID="42", GITHUB_RUN_ATTEMPT="1", GITHUB_JOB="validation",
                        PATH=str(self.root) + os.pathsep + os.environ["PATH"], LC_ALL="C")
        for family in FAMILIES:
            for version in ("10.0.13", "11.0.0"):
                directory = self.root / "shared" / family / version
                directory.mkdir(parents=True)
                (directory / "marker").write_text(version)
        cli = self.root / "dotnet"
        cli.write_text("""#!/usr/bin/env bash
set -eu
case "$1" in
    --version) echo "${FIXTURE_SDK:-11.0.100}" ;;
    --list-runtimes)
        for path in "$DOTNET_ROOT"/shared/*/*; do
            family="$(dirname "$path")"
            printf '%s %s [%s]\\n' "${family##*/}" "${path##*/}" "$family"
        done ;;
    *) exit 1 ;;
esac
""")
        cli.chmod(0o700)

    def verify(self, **changes):
        return subprocess.run(["bash", str(SCRIPT)], cwd=self.temp, env={**self.env, **changes},
                              capture_output=True, text=True, timeout=10)

    def test_only_reviewed_runtime_pair_remains_active(self):
        for _ in range(2):
            result = self.verify()
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertEqual([f"{f} 11.0.0 [{self.root}/shared/{f}]" for f in FAMILIES],
                             result.stdout.splitlines())
        for family in FAMILIES:
            self.assertEqual("10.0.13", (self.root / ".unselected" / family / "10.0.13" / "marker").read_text())

    def test_wrong_sdk_or_job_root_refused_before_moving_runtimes(self):
        for change in ({"FIXTURE_SDK": "10.0.402"}, {"GITHUB_RUN_ATTEMPT": "2"},
                       {"GITHUB_JOB": "../other"}, {"DOTNET_ROOT": str(self.temp)}):
            with self.subTest(change=change):
                self.assertNotEqual(0, self.verify(**change).returncode)
                self.assertFalse((self.root / ".unselected").exists())

    def test_missing_framework_refused(self):
        (self.root / "shared" / FAMILIES[1] / "11.0.0").rename(self.temp / "elsewhere")
        self.assertNotEqual(0, self.verify().returncode)

    def test_linked_runtime_and_unselected_destination_refused(self):
        parent = self.root / "shared" / FAMILIES[1]
        link = parent / "9.0.0"
        link.symlink_to(self.temp, target_is_directory=True)
        self.assertNotEqual(0, self.verify().returncode)
        link.unlink()
        (self.root / ".unselected").symlink_to(self.temp, target_is_directory=True)
        self.assertNotEqual(0, self.verify().returncode)
        self.assertFalse((self.temp / FAMILIES[1]).exists())

    def test_unexpected_extra_framework_is_refused(self):
        (self.root / "shared" / "Unknown" / "11.0.0").mkdir(parents=True)
        self.assertNotEqual(0, self.verify().returncode)


if __name__ == "__main__":
    unittest.main()
