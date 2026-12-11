#!/usr/bin/env python3
"""
2D maps of the mu -> e lepton-swap shifts as a function of the (unswapped) true omega and Q2.

Usage:
  python plot_shifts_2d.py FILE.h5 [FILE2.h5 ...] [--out shifts_2d.png] [--bins 50] [--min-entries 5]

Four panels, x = true omega [GeV], y = true Q2 [GeV^2] (both unswapped), colour = MEAN of the shift
over the events in each bin (log colour scale):
  - Delta omega            [GeV]
  - -Delta Q2              [GeV^2]   (Q2 always decreases under the swap, so the sign is flipped)
  - Delta omega / omega
  - -Delta Q2 / Q2
The swap keeps the lepton 3-momentum fixed (exact shifts, see plot_h5.true_kinematics); only true muon
events (|LepPDG| == 13) are used. At fixed (omega, Q2) the shift still depends on E_mu = E_nu - omega,
so each bin shows an average over the E_nu spread. Bins with fewer than --min-entries events are blank.

Needs numpy + h5py + matplotlib (all in the stage-1 venv, see bash/setup_ndfd.sh).
"""
import argparse
import os
import sys

import numpy as np

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plot_h5 import PARAMRECO_COLS, load_dataset, true_kinematics  # noqa: E402


def mean_map(x, y, z, xedges, yedges, min_entries):
    """Mean of z in each (x, y) bin; NaN where the bin has fewer than min_entries events."""
    counts, _, _ = np.histogram2d(x, y, bins=(xedges, yedges))
    sums, _, _ = np.histogram2d(x, y, bins=(xedges, yedges), weights=z)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = sums / counts
    mean[counts < min_entries] = np.nan
    return mean.T  # pcolormesh wants (ny, nx)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default="shifts_2d.png", help="output image (default shifts_2d.png)")
    ap.add_argument("--bins", type=int, default=50, help="bins per axis (default 50)")
    ap.add_argument("--min-entries", type=int, default=5, help="min events per bin to draw it (default 5)")
    args = ap.parse_args()

    paramreco = load_dataset("nd_paramreco", args.files, PARAMRECO_COLS)
    kin = true_kinematics(paramreco)
    kin_swap = true_kinematics(paramreco, apply_shifts=True)

    omega, q2 = kin["omega"], kin["Q2"]
    d_omega = kin_swap["omega"] - omega
    m_q2 = -(kin_swap["Q2"] - q2)  # -Delta Q2 > 0

    is_mu = np.abs(paramreco["LepPDG"]) == 13
    sel = is_mu & np.isfinite(omega) & np.isfinite(q2) & (omega > 0) & (q2 > 0)
    print(f"{sel.sum()} muon events with omega > 0 and Q2 > 0 (of {is_mu.sum()} muon events)")
    if not sel.any():
        sys.exit("ERROR: no muon events to plot")

    x, y = omega[sel], q2[sel]
    xedges = np.linspace(0., np.percentile(x, 99.5), args.bins + 1)
    yedges = np.linspace(0., np.percentile(y, 99.5), args.bins + 1)

    panels = [
        (d_omega[sel], r"$\langle\Delta\omega\rangle$ [GeV]"),
        (m_q2[sel], r"$\langle-\Delta Q^2\rangle$ [GeV$^2$]"),
        (d_omega[sel] / x, r"$\langle\Delta\omega/\omega\rangle$"),
        (m_q2[sel] / y, r"$\langle-\Delta Q^2/Q^2\rangle$"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(11, 9))
    for ax, (z, label) in zip(axes.ravel(), panels):
        mean = mean_map(x, y, z, xedges, yedges, args.min_entries)
        pos = mean[np.isfinite(mean) & (mean > 0)]
        if pos.size == 0:
            ax.text(0.5, 0.5, "no bins with enough entries", ha="center", transform=ax.transAxes)
        else:
            mesh = ax.pcolormesh(xedges, yedges, np.ma.masked_invalid(mean),
                                 norm=LogNorm(vmin=pos.min(), vmax=pos.max()), cmap="viridis")
            fig.colorbar(mesh, ax=ax, label=label)
        ax.set_xlabel(r"true $\omega$ [GeV] (unswapped)")
        ax.set_ylabel(r"true $Q^2$ [GeV$^2$] (unswapped)")
        ax.set_title(label, fontsize=10)

    fig.suptitle(rf"$\mu\to e$ swap shifts at fixed lepton momentum ({sel.sum()} $\mu$ events, "
                 rf"bins with $\geq${args.min_entries} events)")
    fig.tight_layout()
    fig.savefig(args.out, dpi=150)
    print(f"saved {args.out}")


if __name__ == "__main__":
    sys.exit(main())
