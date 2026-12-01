#!/usr/bin/env bash
# install/install_env.sh [install|ensure]   create or reuse the conda env `sym` and install what this repo needs. Safe to re-run.
#   install  (make install)    create the env if absent, then install what is missing; prints what it did.
#   ensure   (make ensure-env) quick check run before make run / bench / test: silent when the env is ready, else does `install`.
#                              A python the user chose (PY=... other than the env below) is only checked, never changed.
# Installed: this repo (pip install -e ".[server,bench,test]", i.e. what pyproject.toml declares) and the sibling robot_agent
# (-e, when its folder exists; else a note and the server tests skip).
# Env (default `sym`, python 3.12, shared with the sibling simulator repo, so an existing one is reused):
#   CONDA_ENV=name  or  ENV_PREFIX=path   PYTHON_VERSION=3.12   ROBOT_AGENT_DIR=path (default: ../robot_agent)   PY=python in use
# No sudo, no docker, no ROS.
set -euo pipefail

MODE=${1:-install}
case "$MODE" in install|ensure) ;; *) echo "usage: install/install_env.sh [install|ensure]"; exit 2 ;; esac
TAG="[symbolic_robot]"
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CONDA_ENV=${CONDA_ENV:-sym}
PYTHON_VERSION=${PYTHON_VERSION:-3.12}
RA_DIR=${ROBOT_AGENT_DIR:-$ROOT/../robot_agent}
CONDA_BIN=$(command -v mamba || command -v conda || true)
# the conda base folder: `mamba info --base` prints a whole report, so ask conda itself (or read the report line)
conda_base() { { command -v conda >/dev/null 2>&1 && conda info --base 2>/dev/null; } || "$CONDA_BIN" info 2>/dev/null | sed -n "s/^ *base environment *: *\([^ ]*\).*/\1/p" | head -1; }

if [ -z "${ENV_PREFIX:-}" ]; then
  [ -n "$CONDA_BIN" ] || { echo "$TAG conda (or mamba) not found on PATH: install miniconda, or set PY=/path/to/python"; exit 1; }
  ENV_PREFIX="$(conda_base)/envs/$CONDA_ENV"
fi
ENV_PY="$ENV_PREFIX/bin/python"

has() { "$ENV_PY" -c "$1" >/dev/null 2>&1; }
ready() {
  has "import yaml, pytest, fastapi, uvicorn, websockets, symbolic_robot, bench" || return 1
  [ ! -d "$RA_DIR" ] || has "import robot_agent" || return 1
}

if [ "$MODE" = ensure ]; then
  if [ -n "${PY:-}" ] && [ "$PY" != "$ENV_PY" ]; then          # the user's own python wins: check only
    "$PY" -c "import yaml" 2>/dev/null || echo "$TAG note: $PY has no pyyaml; run: make install, or pip install -e . in that python"
    exit 0
  fi
  ! ready || exit 0
fi

# ── create or reuse the env ──────────────────────────────────────────────────
if [ -x "$ENV_PY" ]; then
  echo "$TAG reusing the env at $ENV_PREFIX ($("$ENV_PY" -V 2>&1))"
else
  [ -n "$CONDA_BIN" ] || { echo "$TAG conda (or mamba) not found: cannot create $ENV_PREFIX"; exit 1; }
  echo "$TAG creating the conda env at $ENV_PREFIX with python $PYTHON_VERSION ..."
  "$CONDA_BIN" create -y -p "$ENV_PREFIX" --override-channels -c conda-forge "python=$PYTHON_VERSION"
fi
pip() { "$ENV_PY" -m pip "$@"; }

# ── this repo, then robot_agent ──────────────────────────────────────────────
if has "import yaml, pytest, fastapi, uvicorn, websockets, symbolic_robot, bench"; then
  echo "$TAG symbolic_robot and its dependencies are already installed"
else
  echo "$TAG pip install -e '$ROOT[server,bench,test]'"
  pip install -q --upgrade pip
  pip install -q -e "$ROOT[server,bench,test]"
fi
if [ ! -d "$RA_DIR" ]; then
  echo "$TAG note: no robot_agent folder at $RA_DIR (set ROBOT_AGENT_DIR=...): the server tests will skip and make run needs it"
elif has "import robot_agent"; then
  echo "$TAG robot_agent is already importable"
elif [ -f "$RA_DIR/pyproject.toml" ] || [ -f "$RA_DIR/setup.py" ]; then
  EP_DIR=${EMBODIPLAN_DIR:-$ROOT/../embodiplan}   # robot_agent needs the planner embodiplan (a sibling checkout, not on PyPI)
  if [ -f "$EP_DIR/pyproject.toml" ] && ! has "import embodiplan"; then echo "$TAG pip install -e $EP_DIR"; pip install -q -e "$EP_DIR"; fi
  echo "$TAG pip install -e $RA_DIR"; pip install -q -e "$RA_DIR"
else
  echo "$TAG note: $RA_DIR is not a python package (no pyproject.toml / setup.py): skipped; the Makefile puts it on PYTHONPATH instead"
fi
echo "$TAG env ready: $ENV_PREFIX   next: make test   (or make run ROBOT=factory)"
