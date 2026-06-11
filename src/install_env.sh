#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Create the virtual environment and install all dependencies + MOSFiT.
#
# Two macOS-specific wrinkles are handled here:
#   1. The python.org Python 3.9 build ships without TLS certificates, so pip
#      can't verify HTTPS. We point it at the system CA bundle (/etc/ssl/cert.pem).
#   2. schwimmbad==0.3.0 (a MOSFiT dependency) has a broken setup.py that imports
#      `six` at *build* time. Under pip's default build isolation `six` isn't
#      visible, so the build fails. We pre-install six and build schwimmbad with
#      --no-build-isolation so it can see it.
#
# MOSFiT itself is installed with --no-deps so pip doesn't try to build the
# unbuildable mpi4py==3.1.6 (no macOS wheel, no system MPI). MOSFiT auto-falls
# back to a serial pool when mpi4py is absent.
# ---------------------------------------------------------------------------
set -euo pipefail
PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PYTHON:-python3.9}"               # override with PYTHON=... if needed

# Use macOS system CA bundle for ALL TLS (pip now, requests/astrocats at runtime)
export PIP_CERT=/etc/ssl/cert.pem
export SSL_CERT_FILE=/etc/ssl/cert.pem
export REQUESTS_CA_BUNDLE=/etc/ssl/cert.pem

echo ">> Creating venv at $PROJ/.venv with $PY"
"$PY" -m venv "$PROJ/.venv"
PIP="$PROJ/.venv/bin/pip"

echo ">> Upgrading pip / setuptools / wheel"
"$PIP" install --upgrade pip setuptools wheel

echo ">> Pre-installing build prerequisite (six) for schwimmbad's broken setup.py"
"$PIP" install six

echo ">> Installing schwimmbad==0.3.0 without build isolation (so it sees six)"
"$PIP" install --no-build-isolation schwimmbad==0.3.0

echo ">> Installing remaining dependencies (requirements.in)"
"$PIP" install -r "$PROJ/requirements.in"

echo ">> Installing MOSFiT (no deps -> skips unbuildable mpi4py)"
"$PIP" install --no-deps mosfit==1.2

echo ">> Freezing exact resolved versions into requirements.lock.txt"
"$PIP" freeze > "$PROJ/requirements.lock.txt"

echo ">> DONE. MOSFiT version:"
"$PROJ/.venv/bin/mosfit" --version || true
