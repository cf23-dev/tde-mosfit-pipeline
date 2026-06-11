#!/usr/bin/env python
# ---------------------------------------------------------------------------
# analyze.py -- turn a MOSFiT fit into the three deliverables:
#
#   1) The BLACK-HOLE MASS POSTERIOR  -> results/bhmass_posterior.png  + .txt
#   2) The LIGHT-CURVE FIT (+residuals) -> results/lightcurve_fit.png
#   3) The CORNER PLOT of all parameters -> results/corner.png
#
# It reads MOSFiT's output file `products/walkers.json`, which contains:
#   * the observed photometry (the real data points), AND
#   * many "realizations" = model light curves drawn from the posterior, each
#     tagged with the parameter values that produced it.
#
# KEY ASTRONOMY/STATS IDEAS (plain language):
#   * Each "realization" is one plausible answer the fit considers consistent
#     with the data. The SPREAD across realizations IS the uncertainty.
#   * The "posterior" for a parameter is just the collection of that parameter's
#     values across all realizations -- a histogram of plausible values.
#   * Magnitudes are BACKWARDS: smaller = brighter, so light-curve y-axes are
#     flipped (bright at top).
# ---------------------------------------------------------------------------
import argparse
import json
import os

import matplotlib
matplotlib.use("Agg")           # headless: write PNGs, never open a window
import matplotlib.pyplot as plt
import numpy as np


# ---- nice human-readable labels + units for the model's free parameters -----
PARAM_LABELS = {
    "bhmass":        r"$M_{\rm BH}\ [M_\odot]$",      # black-hole mass
    "starmass":      r"$M_\star\ [M_\odot]$",          # disrupted star mass
    "b":             r"$b$ (impact param.)",            # 0=grazing .. 1=full disruption
    "efficiency":    r"$\epsilon$ (radiative eff.)",
    "Rph0":          r"$R_{\rm ph,0}$",                 # photosphere radius norm.
    "lphoto":        r"$l_{\rm photo}$",                # photosphere power law
    "Tviscous":      r"$T_{\rm viscous}$ [d]",          # viscous delay time
    "nhhost":        r"$n_{\rm H,host}$",               # host extinction column
    "texplosion":    r"$t_{\rm exp}$ [d]",              # disruption time offset
    "variance":      r"$\sigma$ (extra scatter)",
    "codeltatime":   r"$\Delta t_{\rm cov}$",
    "codeltalambda": r"$\Delta\lambda_{\rm cov}$",
}
# parameters that are physically meaningful to view in log10 for the corner plot
LOG_PARAMS = {"bhmass", "Tviscous", "nhhost", "efficiency",
              "Rph0", "variance", "codeltatime", "codeltalambda"}

# consistent colors per photometric band
BAND_COLORS = {
    "u": "#6a3d9a", "g": "#1f78b4", "r": "#33a02c", "i": "#e31a1c",
    "z": "#ff7f00", "y": "#b15928", "NUV": "#984ea3", "FUV": "#4b0082",
    "F225W": "#00868b", "U": "#393b79", "B": "#3182bd", "V": "#31a354",
}


def _f(x):
    """Best-effort float() -- MOSFiT stores some numbers as strings."""
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def load_walkers(path):
    """Load products/walkers.json and return (event_name, entry_dict)."""
    with open(path) as fh:
        data = json.load(fh)
    event = list(data.keys())[0]
    return event, data[event]


def split_photometry(phot):
    """Separate the photometry list into observed vs. model-generated points.

    Observed points come straight from the catalog. Model points are synthetic
    predictions and are tagged with a 'realization' id by MOSFiT.
    """
    obs_det, obs_ul, model = [], [], []
    for p in phot:
        if "band" not in p or "time" not in p:
            continue
        rec = {
            "time": _f(p.get("time")),
            "band": p.get("band"),
            "mag":  _f(p.get("magnitude")),
            "e_mag": _f(p.get("e_magnitude")) if "e_magnitude" in p else np.nan,
            "real": p.get("realization"),
        }
        if np.isnan(rec["mag"]):
            continue
        if rec["real"] is not None:          # synthetic = drawn from posterior
            model.append(rec)
        elif p.get("upperlimit"):            # non-detection (a "fainter than" limit)
            obs_ul.append(rec)
        else:                                # real detection
            obs_det.append(rec)
    return obs_det, obs_ul, model


def collect_parameters(realizations):
    """Build {param_name: np.array of values} for the truly-SAMPLED parameters.

    MOSFiT stores a 'fraction' key (the 0-1 MCMC coordinate) ONLY on parameters
    it actually samples. Derived quantities (e.g. `beta`, `ebv`, computed FROM
    the sampled ones) lack 'fraction'. We keep only the sampled dimensions, so
    the corner plot shows the genuine free parameters (here, 10 of them).
    """
    cols = {}
    for r in realizations:
        for name, val in r.get("parameters", {}).items():
            if (isinstance(val, dict) and "fraction" in val
                    and isinstance(val.get("value"), (int, float))):
                cols.setdefault(name, []).append(float(val["value"]))
    n = len(realizations)
    free = {}
    for name, vals in cols.items():
        arr = np.asarray(vals, dtype=float)
        if len(arr) >= 0.5 * n and np.nanstd(arr) > 0:   # present + actually varies
            free[name] = arr
    return free


def summarize(arr):
    """Median and 68% credible interval (16th/84th percentiles)."""
    lo, med, hi = np.nanpercentile(arr, [16, 50, 84])
    return med, lo, hi


# ----------------------------- plots ----------------------------------------
def plot_bhmass(bhmass, outdir):
    """Histogram of the black-hole-mass posterior, in log10(M/Msun)."""
    logm = np.log10(bhmass)
    med, lo, hi = summarize(logm)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.hist(logm, bins=30, color="#4477aa", alpha=0.85, edgecolor="white")
    for x, ls in [(lo, ":"), (med, "-"), (hi, ":")]:
        ax.axvline(x, color="k", ls=ls, lw=1.5)
    ax.set_xlabel(r"$\log_{10}(M_{\rm BH}/M_\odot)$")
    ax.set_ylabel("number of posterior samples")
    ax.set_title("Black-hole mass posterior (PS1-10jh)")
    txt = (rf"$\log_{{10}} M_{{\rm BH}} = {med:.2f}"
           rf"^{{+{hi-med:.2f}}}_{{-{med-lo:.2f}}}$"
           "\n" rf"$M_{{\rm BH}} \approx {10**med:.2e}\ M_\odot$")
    ax.text(0.97, 0.95, txt, transform=ax.transAxes, ha="right", va="top",
            fontsize=12, bbox=dict(boxstyle="round", fc="white", alpha=0.8))
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "bhmass_posterior.png"), dpi=150)
    plt.close(fig)
    return med, lo, hi


def plot_lightcurve(obs_det, obs_ul, model, outdir):
    """Data + model light curve (top) with residuals (bottom)."""
    bands = [b for b in dict.fromkeys(  # preserve first-seen order, dedupe
        [r["band"] for r in obs_det] + [r["band"] for r in model])]

    fig, (ax, axr) = plt.subplots(
        2, 1, figsize=(9, 8), sharex=True,
        gridspec_kw={"height_ratios": [3, 1], "hspace": 0.05})

    # --- model envelope per band: at each model time, take 16/50/84 pct ------
    model_lookup = {}   # (band) -> {time: [mags...]} for residual computation
    for b in bands:
        col = BAND_COLORS.get(b, "gray")
        pts = [m for m in model if m["band"] == b]
        if not pts:
            continue
        bytime = {}
        for m in pts:
            bytime.setdefault(round(m["time"], 4), []).append(m["mag"])
        times = np.array(sorted(bytime))
        med = np.array([np.median(bytime[t]) for t in times])
        lo  = np.array([np.percentile(bytime[t], 16) for t in times])
        hi  = np.array([np.percentile(bytime[t], 84) for t in times])
        ax.fill_between(times, lo, hi, color=col, alpha=0.25, lw=0)
        ax.plot(times, med, color=col, lw=1.5)
        model_lookup[b] = {t: np.median(v) for t, v in bytime.items()}

    # --- observed detections with error bars --------------------------------
    for b in bands:
        col = BAND_COLORS.get(b, "gray")
        pts = [o for o in obs_det if o["band"] == b]
        if not pts:
            continue
        t = np.array([o["time"] for o in pts])
        m = np.array([o["mag"] for o in pts])
        e = np.array([o["e_mag"] for o in pts])
        e = np.where(np.isnan(e), 0.0, e)
        ax.errorbar(t, m, yerr=e, fmt="o", ms=4, color=col, label=b,
                    capsize=2, lw=1, zorder=5)

    # --- observed upper limits (downward triangles) -------------------------
    for b in bands:
        col = BAND_COLORS.get(b, "gray")
        pts = [o for o in obs_ul if o["band"] == b]
        if not pts:
            continue
        t = np.array([o["time"] for o in pts])
        m = np.array([o["mag"] for o in pts])
        ax.scatter(t, m, marker="v", facecolors="none", edgecolors=col,
                   s=40, zorder=4)

    # Scale the y-axis to the OBSERVED data (a few mag of padding), so that a
    # few wild model realizations can't squash the real light curve. Magnitudes
    # are inverted (bright at top) by setting limits faint->bright.
    omags = [o["mag"] for o in obs_det] + [o["mag"] for o in obs_ul]
    if omags:
        ax.set_ylim(max(omags) + 2.5, min(omags) - 1.5)
    else:
        ax.invert_yaxis()
    ax.set_ylabel("apparent magnitude")
    ax.set_title("PS1-10jh: data (points) vs. MOSFiT TDE model (lines/bands)")
    ax.legend(title="band", ncol=4, fontsize=9, loc="lower right")

    # --- residuals: observed minus model-median, in magnitudes --------------
    axr.axhline(0, color="k", lw=1)
    for b in bands:
        col = BAND_COLORS.get(b, "gray")
        look = model_lookup.get(b, {})
        if not look:
            continue
        mt = np.array(sorted(look))
        for o in obs_det:
            if o["band"] != b:
                continue
            j = int(np.argmin(np.abs(mt - o["time"])))
            resid = o["mag"] - look[mt[j]]
            e = 0.0 if np.isnan(o["e_mag"]) else o["e_mag"]
            axr.errorbar(o["time"], resid, yerr=e, fmt="o", ms=3,
                         color=col, capsize=1.5, lw=0.8)
    axr.set_ylabel("data - model\n(mag)")
    axr.set_xlabel("time [MJD]")
    axr.invert_yaxis()

    fig.savefig(os.path.join(outdir, "lightcurve_fit.png"),
                dpi=150, bbox_inches="tight")
    plt.close(fig)


def plot_corner(free, outdir):
    """Corner plot of the posterior for all free parameters."""
    import corner
    names = list(free.keys())
    # transform the wide-dynamic-range params to log10 for readability
    cols, labels = [], []
    for n in names:
        v = free[n]
        if n in LOG_PARAMS and np.all(v > 0):
            cols.append(np.log10(v))
            base = PARAM_LABELS.get(n, n)
            labels.append("log " + base)
        else:
            cols.append(v)
            labels.append(PARAM_LABELS.get(n, n))
    sample = np.column_stack(cols)
    fig = corner.corner(sample, labels=labels, show_titles=True,
                        title_fmt=".2f", title_kwargs={"fontsize": 8},
                        label_kwargs={"fontsize": 8})
    fig.suptitle("PS1-10jh posterior (corner plot)", fontsize=14)
    fig.savefig(os.path.join(outdir, "corner.png"), dpi=130,
                bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description="Summarize a MOSFiT TDE fit.")
    ap.add_argument("walkers", help="path to products/walkers.json")
    ap.add_argument("-o", "--outdir", default="results",
                    help="directory to write plots/summary into")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    event, ent = load_walkers(args.walkers)
    model = ent["models"][0]
    reals = model["realizations"]
    print(f"Event: {event}   |  realizations (posterior samples): {len(reals)}")

    obs_det, obs_ul, model_pts = split_photometry(ent["photometry"])
    print(f"Observed detections: {len(obs_det)} | upper limits: {len(obs_ul)} "
          f"| model points: {len(model_pts)}")

    free = collect_parameters(reals)
    print(f"Free parameters recovered: {sorted(free)}")
    if "bhmass" not in free:
        raise SystemExit("ERROR: 'bhmass' not found among free parameters; "
                         "cannot produce the black-hole-mass posterior.")

    # 1) black-hole-mass posterior
    med, lo, hi = plot_bhmass(free["bhmass"], args.outdir)

    # 2) light-curve fit + residuals
    plot_lightcurve(obs_det, obs_ul, model_pts, args.outdir)

    # 3) corner plot
    plot_corner(free, args.outdir)

    # text summary of every parameter
    lines = [f"# MOSFiT TDE fit summary -- {event}",
             f"# posterior samples (realizations): {len(reals)}",
             f"# median and 68% credible interval (16th-84th pct)\n"]
    for n in sorted(free):
        m, l, h = summarize(free[n])
        lines.append(f"{n:14s} = {m:.4g}  (+{h-m:.3g} / -{m-l:.3g})")
    logm = np.log10(free["bhmass"])
    mm, ml, mh = summarize(logm)
    lines.append("")
    lines.append(f"log10(M_BH/Msun) = {mm:.3f} (+{mh-mm:.3f} / -{mm-ml:.3f})")
    lines.append(f"M_BH             = {10**mm:.3e} Msun "
                 f"(+{10**mh-10**mm:.2e} / -{10**mm-10**ml:.2e})")
    summary = "\n".join(lines) + "\n"
    with open(os.path.join(args.outdir, "fit_summary.txt"), "w") as fh:
        fh.write(summary)
    print("\n" + summary)
    print(f"Wrote plots + summary to: {args.outdir}/")


if __name__ == "__main__":
    main()
