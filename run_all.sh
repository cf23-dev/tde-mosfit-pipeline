#!/usr/bin/env bash
# ===========================================================================
# run_all.sh -- ONE COMMAND to reproduce the whole PS1-10jh TDE fit pipeline.
#
#   ./run_all.sh            # full pipeline: setup -> data -> short -> long
#   ./run_all.sh setup      # just build the venv + install dependencies
#   ./run_all.sh data       # just download/cache the light curve
#   ./run_all.sh short      # quick smoke-test fit (~2-3 min) + plots
#   ./run_all.sh long       # production fit (LONG -- see warning) + plots
#
# You can tune the run sizes with env vars, e.g.:
#   LONG_WALKERS=60 LONG_ITERS=500 ./run_all.sh long
#
# Design notes:
#   * Everything TLS uses the macOS system CA bundle (the python.org Python 3.9
#     ships without certs).
#   * MOSFiT is told --local-data-only so it fits OUR cached file and never
#     depends on the (currently-offline) Open TDE Catalog website.
#   * --force-copy-at-launch makes MOSFiT set up its working dirs non-interactively.
# ===========================================================================
set -euo pipefail
PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJ"

export SSL_CERT_FILE=/etc/ssl/cert.pem
export PIP_CERT=/etc/ssl/cert.pem
export REQUESTS_CA_BUNDLE=/etc/ssl/cert.pem

PY="$PROJ/.venv/bin/python"
MOSFIT="$PROJ/.venv/bin/mosfit"
EVENT="PS1-10jh"
DATA="data/${EVENT}.json"

# ---- run-size knobs (override from the environment) ------------------------
SHORT_WALKERS="${SHORT_WALKERS:-24}"     # >= 2 x (12 free params) = emcee minimum
SHORT_ITERS="${SHORT_ITERS:-4}"
LONG_WALKERS="${LONG_WALKERS:-40}"
LONG_ITERS="${LONG_ITERS:-300}"

# common MOSFiT flags.
# NOTE: we pass NEITHER --no-copy-at-launch NOR --force-copy-at-launch. That makes
# MOSFiT copy its working folders (models/, modules/, jupyter/) into the project
# SILENTLY and idempotently -- it only fills in files that are missing, so reruns
# are fast and never block on a prompt. --exit-on-prompt is a safety net.
COMMON=(-m tde -e "$DATA" --local-data-only --exit-on-prompt)

stage_setup() {
  if [[ -x "$MOSFIT" ]]; then
    echo ">> venv already present (skip install). MOSFiT: $("$MOSFIT" --version)"
  else
    echo ">> Building virtual environment and installing dependencies..."
    bash "$PROJ/src/install_env.sh"
  fi
}

stage_data() { bash "$PROJ/src/fetch_data.sh"; }

# find the walkers.json MOSFiT just wrote under a given output path
find_walkers() { find "$1" -name walkers.json -print -quit 2>/dev/null; }

stage_short() {
  echo ">> SHORT fit: $SHORT_WALKERS walkers x $SHORT_ITERS iters, fracking OFF (smoke test)"
  rm -rf run/short
  "$MOSFIT" "${COMMON[@]}" -N "$SHORT_WALKERS" -i "$SHORT_ITERS" \
            --no-fracking -S 100 -o run/short
  local w; w="$(find_walkers run/short)"
  [[ -n "$w" ]] || { echo "!! no walkers.json produced"; exit 1; }
  "$PY" "$PROJ/src/analyze.py" "$w" -o results/short
  echo ">> SHORT results in results/short/"
}

# convergence-mode knobs (used when LONG_CONVERGE=1)
LONG_PSRF="${LONG_PSRF:-1.2}"          # target Gelman-Rubin statistic (<= ~1.2 = converged)
LONG_MAXWALL="${LONG_MAXWALL:-9000}"   # hard wall-time cap in SECONDS (safety net)

stage_long() {
  rm -rf run/long
  if [[ "${LONG_CONVERGE:-0}" == "1" ]]; then
    # "Let the robot finish": keep sampling (with fracking) until the chains
    # CONVERGE -- Gelman-Rubin PSRF < $LONG_PSRF -- instead of stopping at a
    # fixed iteration count. -W caps the wall-time so it can never run forever;
    # MOSFiT still writes output when it stops (converged OR walltime hit).
    cat <<EOF
============================================================================
  WARNING: CONVERGENCE RUN ($LONG_WALKERS walkers, fracking ON).
  Runs until Gelman-Rubin PSRF < $LONG_PSRF, capped at ${LONG_MAXWALL}s
  (~$((LONG_MAXWALL/60)) min) of wall time. Single-core; uses one CPU heavily.
  Ctrl-C to abort.
============================================================================
EOF
    "$MOSFIT" "${COMMON[@]}" -N "$LONG_WALKERS" -R "$LONG_PSRF" \
              -W "$LONG_MAXWALL" -S 200 -o run/long
  else
    cat <<EOF
============================================================================
  WARNING: LONG RUN. $LONG_WALKERS walkers x $LONG_ITERS iterations WITH
  fracking. Can take ~30 min to a few hours (single-core).
  (Tune LONG_WALKERS / LONG_ITERS, set LONG_CONVERGE=1 to run-until-converged,
  or Ctrl-C to abort.)
============================================================================
EOF
    "$MOSFIT" "${COMMON[@]}" -N "$LONG_WALKERS" -i "$LONG_ITERS" \
              -S 200 -o run/long
  fi
  local w; w="$(find_walkers run/long)"
  [[ -n "$w" ]] || { echo "!! no walkers.json produced"; exit 1; }
  "$PY" "$PROJ/src/analyze.py" "$w" -o results
  echo ">> FINAL results in results/"
}

case "${1:-all}" in
  setup) stage_setup ;;
  data)  stage_data ;;
  short) stage_setup; stage_data; stage_short ;;
  long)  stage_setup; stage_data; stage_long ;;
  all)   stage_setup; stage_data; stage_short; stage_long ;;
  *) echo "usage: $0 [setup|data|short|long|all]"; exit 2 ;;
esac
