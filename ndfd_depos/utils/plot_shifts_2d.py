#!/usr/bin/env python3
"""
2D maps of the mu -> e lepton-swap shifts as a function of the (unswapped) true omega and Q2.

Usage:
  python plot_shifts_2d.py FILE.h5 [FILE2.h5 ...] [--out shifts_2d.png] [--bins 50] [--min-entries 5]

Four panels, x = true omega [GeV], y = true Q2 [GeV^2] (both unswapped), colour = MEAN of the shift
over the events in each bin (log colour scale).
--swap p (default): electron with the muon's 3-momentum:
  Delta omega [GeV], -Delta Q2 [GeV^2] (Q2 always decreases), and both relative to omega, Q2
--swap E: electron with the muon's energy (omega unchanged, q-vector changes):
  |Delta |q|| [GeV], |Delta Q2| [GeV^2] (sign varies event by event), and both relative to |q|, Q2
Exact shifts, see plot_h5.true_kinematics; only true muon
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
    ap.add_argument("--swap", choices=("p", "E"), default="p",
                    help="p: electron with the muon's 3-momentum (default); E: with the muon's energy")
    ap.add_argument("--out", default=None, help="output image (default shifts_2d.png / shifts_2d_swapE.png)")
    ap.add_argument("--bins", type=int, default=50, help="bins per axis (default 50)")
    ap.add_argument("--min-entries", type=int, default=5, help="min events per bin to draw it (default 5)")
    args = ap.parse_args()
    if args.out is None:
        args.out = "shifts_2d.png" if args.swap == "p" else "shifts_2d_swapE.png"

    paramreco = load_dataset("nd_paramreco", args.files, PARAMRECO_COLS)
    kin = true_kinematics(paramreco)
    kin_swap = true_kinematics(paramreco, apply_shifts=True, swap=args.swap)

    omega, q2, q3 = kin["omega"], kin["Q2"], kin["q3"]
    if args.swap == "p":
        d_a = kin_swap["omega"] - omega  # > 0
        d_q2 = -(kin_swap["Q2"] - q2)    # -Delta Q2 > 0
        norm_a = omega
        lab_a, lab_q2 = r"\Delta\omega", r"-\Delta Q^2"
        lab_a_rel, lab_q2_rel = r"\Delta\omega/\omega", r"-\Delta Q^2/Q^2"
        unit_a = "GeV"
    else:  # same lepton energy: omega unchanged, |q| changes (either sign) -> magnitudes
        d_a = np.abs(kin_swap["q3"] - q3)
        d_q2 = np.abs(kin_swap["Q2"] - q2)
        norm_a = q3
        lab_a, lab_q2 = r"|\Delta|\vec q||", r"|\Delta Q^2|"
        lab_a_rel, lab_q2_rel = r"|\Delta|\vec q||/|\vec q|", r"|\Delta Q^2|/Q^2"
        unit_a = "GeV"

    is_mu = np.abs(paramreco["LepPDG"]) == 13
    sel = is_mu & np.isfinite(omega) & np.isfinite(q2) & (omega > 0) & (q2 > 0) & (q3 > 0)
    print(f"{sel.sum()} muon events with omega > 0 and Q2 > 0 (of {is_mu.sum()} muon events)")
    if not sel.any():
        sys.exit("ERROR: no muon events to plot")

    x, y = omega[sel], q2[sel]
    xedges = np.linspace(0., np.percentile(x, 99.5), args.bins + 1)
    yedges = np.linspace(0., np.percentile(y, 99.5), args.bins + 1)

    panels = [
        (d_a[sel], rf"$\langle{lab_a}\rangle$ [{unit_a}]"),
        (d_q2[sel], rf"$\langle{lab_q2}\rangle$ [GeV$^2$]"),
        (d_a[sel] / norm_a[sel], rf"$\langle{lab_a_rel}\rangle$"),
        (d_q2[sel] / y, rf"$\langle{lab_q2_rel}\rangle$"),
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

    what = "fixed lepton momentum" if args.swap == "p" else "fixed lepton energy"
    fig.suptitle(rf"$\mu\to e$ swap shifts at {what} ({sel.sum()} $\mu$ events, "
                 rf"bins with $\geq${args.min_entries} events)")
    fig.tight_layout()
    fig.savefig(args.out, dpi=150)
    print(f"saved {args.out}")


if __name__ == "__main__":
    sys.exit(main())
