"""The Makefile prepares the python environment itself (`ensure-env`), unless AUTO_INSTALL=0; PY defaults to the shared env `sym`."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def dry(*args):
    out = subprocess.run(["make", "-n", "-C", str(ROOT), "CONDA_BASE=/opt/fakeconda", *args], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_run_test_bench_prepare_the_env_by_default():
    for target in ("run", "test", "bench SUITE=x"):
        assert "install/install_env.sh" in dry(*target.split()), target


def test_auto_install_off_skips_the_env_step():
    for target in ("run", "test", "bench SUITE=x"):
        assert "install/install_env.sh" not in dry(*target.split(), "AUTO_INSTALL=0"), target


def test_py_defaults_to_the_sym_env_and_the_user_wins():
    assert "\"/opt/fakeconda/envs/sym/bin/python\" -m pytest" in dry("test")
    out = dry("test", "PY=/my/python")
    assert "\"/my/python\" -m pytest" in out and "sym/bin/python\" -m pytest" not in out


def test_install_script_parses():
    assert subprocess.run(["bash", "-n", str(ROOT / "install/install_env.sh")]).returncode == 0


def test_run_terminates_the_previous_instance_first_by_default():
    out = dry("run", "AUTO_INSTALL=0", "PORT=8132")
    assert "stopped pid" in out and ".server-8132.pid" in out
    assert out.index("stopped pid") < out.index("-m symbolic_robot run")


def test_restart_off_keeps_the_old_behaviour():
    out = dry("run", "AUTO_INSTALL=0", "RESTART=0")
    assert "stopped pid" not in out and "already running" in out
