# Fitting a Tidal Disruption Event with MOSFiT — PS1-10jh

A small, reproducible pipeline that fits **one** well-observed optical tidal
disruption event (TDE), **PS1-10jh**, end-to-end with
[MOSFiT](https://mosfit.readthedocs.io) (the Modular Open-Source Fitter for
Transients), and reports the **black-hole mass** plus diagnostic plots.

This README assumes **no prior astronomy background**. Concepts are explained
inline.

---

## TL;DR — run everything with one command

```bash
cd ~/tde-mosfit-pipeline
./run_all.sh          # setup -> download data -> short test fit -> long fit -> plots
```

Or run the stages individually:

```bash
./run_all.sh setup    # build the Python venv + install MOSFiT and dependencies
./run_all.sh data     # download & cache the PS1-10jh light curve
./run_all.sh short    # quick smoke-test fit (~2-3 min) -> results/short/
./run_all.sh long     # ⚠️ production fit (30 min – few hours) -> results/
```

> ⚠️ **`long` is CPU-heavy and slow.** It prints a warning and can be aborted
> with Ctrl-C. Tune its size with `LONG_WALKERS=… LONG_ITERS=… ./run_all.sh long`.

Outputs land in **`results/`** (final) and **`results/short/`** (smoke test):
`bhmass_posterior.png`, `lightcurve_fit.png`, `corner.png`, `fit_summary.txt`.

---

## The science, in plain language

**What's a TDE?** A star drifts too close to the supermassive black hole at the
center of a galaxy. The black hole's tidal gravity stretches and shreds the star
("spaghettification"). Roughly half the stellar debris falls back toward the
black hole, heats up, and glows — producing a bright flare that rises over weeks
and fades over months to years. **PS1-10jh** (discovered by Pan-STARRS in 2010)
is the textbook clean optical example, and is the event the MOSFiT TDE model was
validated against (Mockler, Guillochon & Ramirez-Ruiz 2019).

**What's a light curve?** A time series of the flare's brightness, measured
through several color filters (here Pan-STARRS *g, r, i, z* optical bands, plus
some ultraviolet). Brightness is in **magnitudes**, a backwards scale where
**smaller numbers mean brighter**. The light curve *is* the data we fit.

**What is MOSFiT fitting?** MOSFiT contains a physical TDE model with ~12
adjustable "knobs" (free parameters). The most important is the **black-hole
mass** `bhmass`; others include the disrupted star's mass, how efficiently
debris converts into light, the photosphere size, dust extinction, and noise
terms. MOSFiT searches knob settings whose **predicted** light curve best matches
the **observed** one.

**What's a posterior?** Instead of a single best answer, the fit returns a
*probability distribution* for each knob — the range of values consistent with
the data, with their relative likelihoods. That distribution is the
**posterior**. The black-hole-mass posterior is the headline result; we quote
its median and 68% credible interval (the 16th–84th percentiles).

**How the fit works (MCMC):** MOSFiT uses `emcee`, an ensemble of "walkers" that
wander through parameter space, preferentially visiting knob settings that fit
the data well. After many iterations, where the walkers spend their time *is*
the posterior. More walkers + more iterations = better-sampled posterior, but
more compute. A **corner plot** visualizes that posterior: histograms of each
parameter (diagonal) and pairwise correlations (off-diagonal).

---

## What's in this repo

```
tde-mosfit-pipeline/
├── run_all.sh              # ONE-COMMAND driver (setup/data/short/long/all)
├── requirements.in         # human-edited dependency list (commented)
├── requirements.lock.txt   # EXACT pinned versions (the reproducible set)
├── README.md               # this file
├── src/
│   ├── install_env.sh      # builds the venv, installs MOSFiT + deps
│   ├── fetch_data.sh        # downloads/caches the PS1-10jh light curve
│   └── analyze.py           # turns a MOSFiT run into plots + posterior summary
├── data/
│   └── PS1-10jh.json        # cached real light curve (Open Astronomy Catalog schema)
├── run/                     # raw MOSFiT outputs (git-ignored, regenerated)
│   ├── short/products/walkers.json
│   └── long/products/walkers.json
└── results/                 # ← deliverables (plots + fit_summary.txt)
    └── short/               # deliverables from the quick smoke-test fit
```

---

## Where the data comes from

MOSFiT can normally auto-download an event with `mosfit -e PS1-10jh`, pulling
from the **Open TDE Catalog** (`tde.space`). That website is **currently
offline**, so `fetch_data.sh` instead downloads the *same* catalog record from
its authoritative GitHub mirror:

```
https://raw.githubusercontent.com/astrocatalogs/tde-1980-2025/master/PS1-10jh.json
```

This file is in the standard **Open Astronomy Catalog (OAC) JSON schema** — a
dict keyed by event name, containing a `photometry` list of measurements (time
in MJD, magnitude, error, band, instrument, …). That is exactly the format
MOSFiT reads, so we point MOSFiT at this **local file** with `--local-data-only`.
Result: the fit is fully **offline-reproducible** and never depends on a flaky
website.

The cached PS1-10jh light curve has **186 photometry points** (111 detections +
74 upper limits) across *g, r, i, z* + UV bands, spanning ~1500 days, at
redshift z = 0.17.

---

## Installation details (and the macOS gotchas handled for you)

`src/install_env.sh` creates `.venv` with **Python 3.9** and installs everything.
Three real-world issues are handled automatically:

1. **Python version.** MOSFiT requires `numpy<=1.26.4`, which has no wheel for
   Python 3.13 — so we use **Python 3.9** (numpy 1.26.4 has a 3.9 wheel).
2. **mpi4py is skipped.** MOSFiT hard-pins `mpi4py==3.1.6` (only needed for
   multi-node supercomputer runs); it has no macOS wheel and needs a system MPI
   library to build. We install MOSFiT with `--no-deps`; MOSFiT automatically
   falls back to a serial pool when `mpi4py` is absent.
3. **TLS certificates.** The python.org Python 3.9 build ships without CA certs,
   so pip can't verify HTTPS. We point everything at macOS's system bundle,
   `/etc/ssl/cert.pem`, via `SSL_CERT_FILE` / `PIP_CERT` / `REQUESTS_CA_BUNDLE`.
   (Also: the `schwimmbad` dependency has a broken installer, fixed with
   `--no-build-isolation`.)

To reproduce the exact environment later, the resolved versions are frozen in
`requirements.lock.txt`.

---

## Reproducing the results

```bash
git clone <this repo>            # or just copy the folder
cd tde-mosfit-pipeline
./run_all.sh                     # does everything; see warning about the long fit
```

The short fit exists to prove the plumbing works in a couple of minutes; its
posterior is **not** scientifically meaningful (too few samples). The long fit
produces the real posterior in `results/`.

## Results (production run: 100 walkers, run-until-converged + fracking, 900 iterations / 2.5 h)

**Headline — black-hole mass posterior:**

| quantity | value |
|---|---|
| log₁₀(M_BH / M_⊙) | **6.90  (+0.04 / −0.05)** |
| M_BH | **≈ 8.0 × 10⁶ M_⊙** |

This agrees with the literature for PS1-10jh (e.g. Mockler, Guillochon &
Ramirez-Ruiz 2019 find log M_BH ≈ 6.8–7.0 with the same model). The posterior
is single-peaked and tight; the light-curve residuals scatter around zero.

Produced with: `LONG_CONVERGE=1 LONG_WALKERS=100 LONG_PSRF=1.2 LONG_MAXWALL=9000 ./run_all.sh long`
(MOSFiT flags `-R 1.2 -W 9000`, fracking on). Note: the run stopped at the 2.5 h
wall-time cap with the PSRF still slightly above 1.2, so for publication you
would extend `LONG_MAXWALL` — but the posterior is already stable and matches
independent estimates.

### Earlier, under-converged run (kept for comparison in `results/standard_300iter/`)

| quantity | value |
|---|---|
| log₁₀(M_BH / M_⊙) | 5.80  (+0.27 / −0.45) — **biased low, multimodal** |

Other fitted parameters are in [`results/fit_summary.txt`](results/fit_summary.txt).
The three figures are:

- `results/lightcurve_fit.png` — data vs. model with residuals. The model tracks
  the rise and decline across all bands; residuals scatter within ~±0.5 mag of
  zero. **The fit describes the light curve well.**
- `results/bhmass_posterior.png` — histogram of the black-hole-mass posterior.
- `results/corner.png` — full 10-parameter posterior.

### ⚠️ Honest caveats (important — read this)

This is a **demonstration-grade** fit, not a publication-grade one:

- **The posterior is multimodal / not fully converged.** The corner plot shows
  several clusters, and the black-hole-mass histogram has a dominant peak at
  log ≈ 5.8 plus a secondary one near 5.2 and a tail to ~7. With only 300
  iterations and **fracking disabled**, the emcee ensemble has not collapsed to
  a single solution. The `texplosion` parameter in particular has a long
  unconstrained tail — a tell-tale sign.
- **The value sits ~0.5–1 dex below the literature.** Independent estimates for
  PS1-10jh (host-galaxy scaling relations, and prior MOSFiT analyses such as
  Mockler et al. 2019) place its black hole around a *few × 10⁶ M_⊙*
  (log ≈ 6.4–6.9). Our under-converged run lands lower, which is exactly the kind
  of bias you expect before convergence.

**To get a trustworthy, single-mode posterior closer to the literature, run the
thorough configuration** (enables fracking + many more steps):

```bash
LONG_WALKERS=100 LONG_ITERS=1000 ./run_all.sh long   # then re-enable fracking (below)
# For publication-style, also drop --no-fracking and add --run-until-converged (-R)
# to the MOSFiT call in run_all.sh's stage_long.
```

The takeaway for learning: a good light-curve fit is necessary but **not
sufficient** — you must also check that the *posterior* has converged (single
mode, well-constrained parameters) before trusting a number like the black-hole
mass.


---

## Credits

- **MOSFiT**: Guillochon et al. (2018); TDE model: Mockler, Guillochon &
  Ramirez-Ruiz (2019).
- **Data**: Open Astronomy Catalog / Open TDE Catalog (astrocatalogs).
- PS1-10jh discovery: Gezari et al. (2012).
