"""Make convention: `make ci` and a commented HOST default. Dry runs only; the household suite is never started."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def dry(target):
    # a dry run only prints the recipe; nothing is executed
    out = subprocess.run(["make", "-n", "-C", str(ROOT), "CONDA_BASE=/opt/fakeconda", target], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_ci_is_the_same_as_test_so_the_slow_suite_runs_once():
    assert dry("ci") == dry("test") != ""


def test_ci_is_listed_in_the_header_and_readme():
    assert "ci" in (ROOT / "Makefile").read_text().split("\n\n")[0]
    assert "make ci" in (ROOT / "README.md").read_text()


def test_host_default_has_a_comment_directly_above():
    lines = (ROOT / "Makefile").read_text().splitlines()
    i = next(n for n, line in enumerate(lines) if line.startswith("HOST"))
    assert lines[i - 1].lstrip().startswith("#") and "0.0.0.0" in lines[i - 1]
