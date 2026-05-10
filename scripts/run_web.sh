#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_ROOT}"

if [[ -f ".env" ]]; then
  EXISTING_VIDEO2ROBOT_HOST="${VIDEO2ROBOT_HOST:-}"
  EXISTING_VIDEO2ROBOT_PORT="${VIDEO2ROBOT_PORT:-}"
  EXISTING_VIDEO2ROBOT_PHMR_ENV="${VIDEO2ROBOT_PHMR_ENV:-}"
  EXISTING_VIDEO2ROBOT_WEB_PASSWORD="${VIDEO2ROBOT_WEB_PASSWORD:-}"
  EXISTING_VIDEO2ROBOT_COOKIE_SECRET="${VIDEO2ROBOT_COOKIE_SECRET:-}"
  EXISTING_CONDA_EXE="${CONDA_EXE:-}"
  set -a
  # shellcheck disable=SC1091
  source ".env"
  set +a
  [[ -n "${EXISTING_VIDEO2ROBOT_HOST}" ]] && VIDEO2ROBOT_HOST="${EXISTING_VIDEO2ROBOT_HOST}"
  [[ -n "${EXISTING_VIDEO2ROBOT_PORT}" ]] && VIDEO2ROBOT_PORT="${EXISTING_VIDEO2ROBOT_PORT}"
  [[ -n "${EXISTING_VIDEO2ROBOT_PHMR_ENV}" ]] && VIDEO2ROBOT_PHMR_ENV="${EXISTING_VIDEO2ROBOT_PHMR_ENV}"
  [[ -n "${EXISTING_VIDEO2ROBOT_WEB_PASSWORD}" ]] && VIDEO2ROBOT_WEB_PASSWORD="${EXISTING_VIDEO2ROBOT_WEB_PASSWORD}"
  [[ -n "${EXISTING_VIDEO2ROBOT_COOKIE_SECRET}" ]] && VIDEO2ROBOT_COOKIE_SECRET="${EXISTING_VIDEO2ROBOT_COOKIE_SECRET}"
  [[ -n "${EXISTING_CONDA_EXE}" ]] && CONDA_EXE="${EXISTING_CONDA_EXE}"
fi

HOST="${VIDEO2ROBOT_HOST:-0.0.0.0}"
PORT="${VIDEO2ROBOT_PORT:-8000}"
PHMR_ENV="${VIDEO2ROBOT_PHMR_ENV:-phmr_pt2.6}"
CONDA_EXE="${CONDA_EXE:-$(command -v conda || true)}"

if [[ -z "${CONDA_EXE}" && -x "/home/lql/Miniconda/bin/conda" ]]; then
  CONDA_EXE="/home/lql/Miniconda/bin/conda"
fi

if [[ -z "${CONDA_EXE}" ]]; then
  echo "conda not found. Set CONDA_EXE in .env or ensure conda is on PATH." >&2
  exit 1
fi

exec "${CONDA_EXE}" run -n "${PHMR_ENV}" --no-capture-output \
  python -m uvicorn web.app:app --host "${HOST}" --port "${PORT}"
