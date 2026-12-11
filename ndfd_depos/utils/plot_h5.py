#!/usr/bin/env python3
"""
Plots from stage-1 ND-FD pair h5 files.

Usage:
  python plot_h5.py FILE.h5 [FILE2.h5 ...] [--out kinematics_true.png] [--bins 60] [--cc-only]

Plots (one figure, one panel each), all TRUE GENIE quantities from nd_paramreco (copied from the CAF),
in GeV (Q2 in GeV^2):
  - E_nu                         = Ev
  - omega = E_nu - E_lep         = Ev - LepE   (for NC, LepE is the outgoing neutrino)
  - |q|   = |p_nu - p_lep|       from NuMomX/Y/Z and LepMomX/Y/Z
  - Q2                           = Q2  (CAF: -q^2 from the nu and lepton 4-vectors)
  - W                            = W   (CAF: sqrt(M^2 + 2 M omega - Q2), M = 0.939; NaN rows dropped)
  - gamma_mu = E_mu / m_mu       muon events only (|LepPDG| == 13)
  - m_mu / gamma_mu = m_mu^2/E_mu muon events only
CC and NC are drawn separately (unless --cc-only); the muon panels only contain true muon-flavour CC.
Note: momenta are in the original GENIE frame (not rotated by the throws); everything here is
rotation-invariant, so that does not matter.

Needs numpy + h5py + matplotlib (all in the stage-1 venv, see bash/setup_ndfd.sh).
"""
import argparse
import sys

import h5py
import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

M_MU = 0.1056583755  # GeV

PARAMRECO_COLS = ("Ev", "LepE", "LepPDG", "isCC", "Q2", "W",
                  "NuMomX", "NuMomY", "NuMomZ", "LepMomX", "LepMomY", "LepMomZ")


def load_dataset(dataset_name, files, cols):
    """Concatenate the given columns of dataset_name over all files."""
    parts = {c: [] for c in cols}
    for fname in files:
        with h5py.File(fname, "r") as fin:
            if dataset_name not in fin:
                sys.exit(f"ERROR: {fname} has no {dataset_name} dataset (stage 1 run without --param_reco_file?)")
            data = fin[dataset_name][:]
        for c in cols:
            parts[c].append(data[c])
    return {c: np.concatenate(parts[c]) for c in cols}


def true_kinematics(paramreco):
    """Derived true kinematic variables (GeV) from nd_paramreco columns."""
    ev, elep = paramreco["Ev"].astype(np.float64), paramreco["LepE"].astype(np.float64)
    qx = paramreco["NuMomX"] - paramreco["LepMomX"]
    qy = paramreco["NuMomY"] - paramreco["LepMomY"]
    qz = paramreco["NuMomZ"] - paramreco["LepMomZ"]
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    gamma_mu = np.where(is_mu, elep / M_MU, np.nan)
    return {
        "Ev": ev,
        "omega": ev - elep,
        "q3": np.sqrt(qx**2 + qy**2 + qz**2).astype(np.float64),
        "Q2": paramreco["Q2"].astype(np.float64),
        "W": paramreco["W"].astype(np.float64),
        "gamma_mu": gamma_mu,
        "mmu_over_gamma": M_MU / gamma_mu,
        "omegammu_over_gamma": (ev - elep)* M_MU / gamma_mu,
    }


# (key, x label, muon-only)
PANELS = [
    ("Ev", r"true $E_\nu$ [GeV]", False),
    ("omega", r"true $\omega = E_\nu - E_\ell$ [GeV]", False),
    ("q3", r"true $|\vec q| = |\vec p_\nu - \vec p_\ell|$ [GeV]", False),
    ("Q2", r"true $Q^2$ [GeV$^2$]", False),
    ("W", r"true $W$ [GeV]", False),
    ("gamma_mu", r"true $\gamma_\mu = E_\mu / m_\mu$", True),
    ("mmu_over_gamma", r"true $m_\mu / \gamma_\mu$ [GeV]", True),
    ("omegammu_over_gamma", r"true $\omega m_\mu / \gamma_\mu$ [GeV]", True),
]

def hist_panel(ax, values, masks, bins, xlabel):
    """Step histograms of values for each (label, mask); range from the finite values' 0.5-99.5 percentiles."""
    finite = np.isfinite(values)
    sel = np.zeros_like(finite)
    for _, m in masks:
        sel |= m
    v_all = values[finite & sel]
    if len(v_all) == 0:
        ax.text(0.5, 0.5, "no entries", ha="center", va="center", transform=ax.transAxes)
        ax.set_xlabel(xlabel)
        return
    lo, hi = np.percentile(v_all, [0.5, 99.5])
    if lo == hi:
        lo, hi = lo - 0.5, hi + 0.5
    lo = min(lo, 0.) if lo >= 0 and lo < 0.1 * hi else lo  # start at 0 for positive-ish quantities
    for label, m in masks:
        v = values[finite & m]
        ax.hist(v, bins=bins, range=(lo, hi), histtype="step", lw=1.5, label=f"{label} ({len(v)})")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("events / bin")
    ax.legend(fontsize=8)


def plot_kinematics(paramreco, out, bins, cc_only):
    kin = true_kinematics(paramreco)
    is_cc = paramreco["isCC"].astype(bool)
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    pdg = paramreco["LepPDG"]

    general_masks = [("CC", is_cc)] if cc_only else [("CC", is_cc), ("NC", ~is_cc)]
    muon_masks = [(r"$\mu^-$", pdg == 13), (r"$\mu^+$", pdg == -13)]

    ncols = 4
    nrows = int(np.ceil(len(PANELS) / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.5 * ncols, 3.8 * nrows))
    axes = axes.ravel()
    for ax, (key, xlabel, muon_only) in zip(axes, PANELS):
        hist_panel(ax, kin[key], muon_masks if muon_only else general_masks, bins, xlabel)
    for ax in axes[len(PANELS):]:
        ax.axis("off")

    n_nan_w = np.sum(~np.isfinite(kin["W"]))
    fig.suptitle(f"True kinematics from nd_paramreco ({len(is_cc)} events, {is_mu.sum()} with a muon)")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"saved {out}")
    if n_nan_w:
        print(f"note: {n_nan_w} events with non-finite W (sqrt of negative W^2) not plotted")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="kinematics_true.png", help="output image (default kinematics_true.png)")
    ap.add_argument("--bins", type=int, default=60)
    ap.add_argument("--cc-only", action="store_true", help="general panels: plot only true CC events")
    args = ap.parse_args()

    # open h5 files and check that they have the same datasets
    datasets = None
    for fname in args.files:
        with h5py.File(fname, "r") as fin:
            if datasets is None:
                datasets = set(fin.keys())
            elif set(fin.keys()) != datasets:
                sys.exit(f"ERROR: {fname} has different datasets than previous files")

    paramreco = load_dataset("nd_paramreco", args.files, PARAMRECO_COLS)
    plot_kinematics(paramreco, args.out, args.bins, args.cc_only)


if __name__ == "__main__":
    sys.exit(main())
