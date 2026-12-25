"""Regression tests for run_checklist exit codes and verification semantics.

run_checklist.py's terminal marker treats any non-"pass" live_status as "FAIL"
text, but its exit-code logic used to only fire on the literal string "fail" --
so a test_item with a missing/empty `check` command (live_status="pending")
printed a FAIL line and a stale-status MISMATCH, yet the script's own process
exit code stayed 0. Any caller that only checks the exit code (a pre-commit
hook, a CI step, `run_checklist.py && echo ok`) would see success while the
printed report said otherwise. No test file for run_checklist.py existed
before this one.
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import run_checklist  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def _write_checklist(path: Path, *, with_check: bool, status: str = "pass") -> None:
    test_item_lines = [
        "          - id: T1",
        "            category: regression",
        "            description: fixture item",
    ]
    if with_check:
        test_item_lines.append('            check: "python -c \\"pass\\""')
    test_item_lines.append(f"            status: {status}")

    path.write_text(
        "project: _run_checklist_fixture\n"
        "repo_root: qa_manager\n"
        "requirements:\n"
        "  - id: R1\n"
        "    description: fixture requirement\n"
        "    quality_dimension: reliability\n"
        "    dev_items:\n"
        "      - id: R1-D1\n"
        "        description: fixture dev item\n"
        "        test_items:\n"
        + "\n".join(test_item_lines)
        + "\n",
        encoding="utf-8",
    )


class RunChecklistExitCodeTests(unittest.TestCase):
    def test_missing_check_command_fails_the_exit_code_not_only_the_marker(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / "checklist.yaml"
            _write_checklist(fixture, with_check=False)
            exit_code = run_checklist.main([str(fixture)])
        self.assertEqual(
            exit_code,
            1,
            "a test_item with no check command (live_status='pending') must fail "
            "the script's exit code, matching the printed FAIL marker -- not exit 0",
        )

    def test_passing_check_command_still_exits_zero(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / "checklist.yaml"
            _write_checklist(fixture, with_check=True)
            exit_code = run_checklist.main([str(fixture)])
        self.assertEqual(exit_code, 0)

    def test_stale_recorded_status_fails_the_exit_code(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / "checklist.yaml"
            _write_checklist(fixture, with_check=True, status="fail")
            exit_code = run_checklist.main([str(fixture)])
        self.assertEqual(
            exit_code,
            1,
            "a stale recorded status must fail the script's exit code, as documented",
        )


class RunChecklistArgumentTests(unittest.TestCase):
    """An unexpected argument must stop before any check runs, not start a full run."""

    def _run(self, argv):
        import contextlib
        import io

        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            code = run_checklist.main(argv)
        return code, buffer.getvalue()

    def test_help_prints_usage_and_runs_nothing(self):
        code, out = self._run(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("Usage:", out)
        self.assertNotIn("item(s) checked", out)

    def test_extra_argument_after_the_checklist_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            fixture = Path(folder) / "checklist.yaml"
            _write_checklist(fixture, with_check=True)
            code, out = self._run([str(fixture), "--help"])
        self.assertEqual(code, 2)
        self.assertNotIn("item(s) checked", out)


if __name__ == "__main__":
    unittest.main()
