#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Download the public light curve for our target TDE and cache it in data/.
#
# WHY WE DON'T JUST USE `mosfit -e PS1-10jh`:
#   MOSFiT's built-in downloader pulls from tde.space (the Open TDE Catalog web
#   frontend), which is currently OFFLINE. So instead we fetch the SAME catalog
#   record directly from its authoritative GitHub mirror (the astrocatalogs data
#   repo), which is reliable. The file is in the standard Open Astronomy Catalog
#   (OAC) JSON schema, which is exactly what MOSFiT reads. We then point MOSFiT
#   at this LOCAL file, so every rerun is offline-reproducible.
#
# WHAT A "LIGHT CURVE" IS:
#   A time series of how bright the object was (its "magnitude") in different
#   color filters/bands (here Pan-STARRS g, r, i, z optical bands, plus some UV).
#   Brightness vs. time -- that curve is what we fit a physical model to.
#   NOTE: magnitudes are BACKWARDS -- smaller number = brighter.
# ---------------------------------------------------------------------------
set -euo pipefail
PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export SSL_CERT_FILE=/etc/ssl/cert.pem        # macOS system CA bundle (TLS verify)

EVENT="PS1-10jh"
OUT="$PROJ/data/${EVENT}.json"
URL="https://raw.githubusercontent.com/astrocatalogs/tde-1980-2025/master/${EVENT}.json"

if [[ -s "$OUT" ]]; then
  echo ">> $EVENT data already cached at data/${EVENT}.json (skipping download)"
else
  echo ">> Downloading $EVENT light curve from astrocatalogs mirror..."
  curl -fSL -m 60 "$URL" -o "$OUT"
  echo ">> Saved $(wc -c < "$OUT" | tr -d ' ') bytes to data/${EVENT}.json"
fi

# Quick human-readable summary of what we just cached.
"$PROJ/.venv/bin/python" - "$OUT" <<'PY'
import json, sys
from collections import Counter
d = json.load(open(sys.argv[1])); ev = list(d)[0]; o = d[ev]
phot = o.get("photometry", [])
det = [p for p in phot if 'magnitude' in p and not p.get('upperlimit')]
ul  = [p for p in phot if p.get('upperlimit')]
print(f"   event        : {ev}")
print(f"   redshift z    : {o['redshift'][0]['value']}")
print(f"   photometry    : {len(phot)} points  ({len(det)} detections, {len(ul)} upper limits)")
print(f"   bands (detect): {dict(Counter(p.get('band','?') for p in det))}")
ts = [float(p['time']) for p in det]
print(f"   time span MJD : {min(ts):.1f} -> {max(ts):.1f}  ({max(ts)-min(ts):.0f} days)")
PY
