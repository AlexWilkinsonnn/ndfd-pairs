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
  - omega m_mu / gamma_mu        muon events only (GeV^2; ~ size of the Q2 shift below)
omega, Q2 and W are also drawn (dashed) after a mu -> e swap at fixed lepton 3-momentum
(exact shifts, only true muon events change; see true_kinematics).
A panel shows the shifts (d_omega, d_W, -d_Q2) vs true E_mu, muon events only, log-log; three more show the
relative shifts d_omega/omega, -d_Q2/Q2, d_W/W vs omega, Q2, W (muon events only, log-log).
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
M_E = 0.0005109989461  # GeV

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


M_NUCLEON = 0.939  # GeV, same M the CAF uses for W

# variables that change under the mu -> e swap (the others are drawn only once)
SHIFTED_KEYS = ("omega", "Q2", "W")


def true_kinematics(paramreco, apply_shifts=False):
    """Derived true kinematic variables (GeV) from nd_paramreco columns.

    If apply_shifts = True, the variables are recomputed after swapping the muon with an electron
    of the SAME 3-momentum (neutrino unchanged), so q-vector is unchanged and only the lepton energy
    changes, by Delta = E_mu - E_e = (m_mu^2 - m_e^2) / (E_mu + E_e)  (exact, no E >> m approximation):
        omega' = omega + Delta
        Q2'    = |q|^2 - omega'^2 = Q2 - 2 omega Delta - Delta^2
        W'^2   = M^2 + 2 M omega' - Q2' = W^2 + 2 Delta (M + omega) + Delta^2
    Only true muon events (|LepPDG| == 13) are shifted; Delta = 0 for all others.
    """
    ev, elep = paramreco["Ev"].astype(np.float64), paramreco["LepE"].astype(np.float64)
    qx = paramreco["NuMomX"] - paramreco["LepMomX"]
    qy = paramreco["NuMomY"] - paramreco["LepMomY"]
    qz = paramreco["NuMomZ"] - paramreco["LepMomZ"]
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    gamma_mu = np.where(is_mu, elep / M_MU, np.nan)

    omega = ev - elep
    q2 = paramreco["Q2"].astype(np.float64)
    w = paramreco["W"].astype(np.float64)
    if apply_shifts:
        # electron energy with the muon's momentum; clip guards float32 LepE slightly below m_mu
        e_e = np.sqrt(np.clip(elep**2 - M_MU**2, 0., None) + M_E**2)
        delta = np.where(is_mu, (M_MU**2 - M_E**2) / (elep + e_e), 0.)
        w2 = w**2 + 2. * delta * (M_NUCLEON + omega) + delta**2
        q2 = q2 - 2. * omega * delta - delta**2
        omega = omega + delta
        w = np.sqrt(w2)  # stays NaN where the CAF W was NaN

    return {
        "Ev": ev,
        "omega": omega,
        "q3": np.sqrt(qx**2 + qy**2 + qz**2).astype(np.float64),
        "Q2": q2,
        "W": w,
        "gamma_mu": gamma_mu,
        "mmu_over_gamma": M_MU / gamma_mu,
        "omegammu_over_gamma": (ev - elep) * M_MU / gamma_mu,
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
    ("omegammu_over_gamma", r"true $\omega m_\mu / \gamma_\mu$ [GeV$^2$]", True),
]

def hist_panel(ax, values, masks, bins, xlabel, values_shifted=None):
    """Step histograms of values for each (label, mask); range from the finite values' 0.5-99.5 percentiles.
    If values_shifted is given, it is drawn on top with a dashed line of the same colour and binning."""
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
        _, _, patches = ax.hist(v, bins=bins, range=(lo, hi), histtype="step", lw=1.5, label=f"{label} ({len(v)})")
        if values_shifted is not None:
            vs = values_shifted[np.isfinite(values_shifted) & m]
            ax.hist(vs, bins=bins, range=(lo, hi), histtype="step", lw=1.5, ls="--",
                    color=patches[0].get_edgecolor(), label=rf"{label}, $\mu\to e$ swap")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("events / bin")
    ax.legend(fontsize=8)


def shift_panel(ax, kin, kin_swap, e_mu, is_mu):
    """Size of the mu -> e swap shifts vs true muon energy (muon events only), log-log.
    Signs are fixed (omega, W go up; Q2 goes down), so magnitudes are plotted: d_omega, d_W, -d_Q2."""
    series = [
        (r"$\Delta\omega$ [GeV]", kin_swap["omega"] - kin["omega"]),
        (r"$\Delta W$ [GeV]", kin_swap["W"] - kin["W"]),
        (r"$-\Delta Q^2$ [GeV$^2$]", -(kin_swap["Q2"] - kin["Q2"])),
    ]
    for label, d in series:
        ok = is_mu & np.isfinite(d) & (d > 0) & (e_mu > 0)
        ax.scatter(e_mu[ok], d[ok], s=2, alpha=0.4, label=label, rasterized=True)
        n_bad = np.sum(is_mu & np.isfinite(d) & (d <= 0))
        if n_bad:
            print(f"note: {n_bad} muon events with non-positive {label} not shown (log scale)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(r"true $E_\mu$ [GeV]")
    ax.set_ylabel(r"shift from $\mu\to e$ swap")
    ax.set_title(r"$\mu\to e$ shifts vs $E_\mu$", fontsize=10)
    ax.legend(fontsize=8, markerscale=4)


# (key, x label, y label, sign): sign makes the relative change positive for the log axis
REL_PANELS = [
    ("omega", r"true $\omega$ [GeV]", r"$\Delta\omega / \omega$", +1),
    ("Q2", r"true $Q^2$ [GeV$^2$]", r"$-\Delta Q^2 / Q^2$", -1),
    ("W", r"true $W$ [GeV]", r"$\Delta W / W$", +1),
]


def rel_shift_panel(ax, x, x_swap, is_mu, xlabel, ylabel, sign):
    """Relative mu -> e shift (x_swap - x)/x vs the nominal x, muon events only, log-log."""
    rel = sign * (x_swap - x) / np.where(x != 0, x, np.nan)
    ok = is_mu & np.isfinite(rel) & (rel > 0) & (x > 0)
    ax.scatter(x[ok], rel[ok], s=2, alpha=0.4, rasterized=True)
    n_bad = np.sum(is_mu & np.isfinite(x_swap) & np.isfinite(x) & ~ok)
    if n_bad:
        print(f"note: {n_bad} muon events not shown in {ylabel} panel (non-positive value or shift, log scale)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(rf"relative $\mu\to e$ shift ({ok.sum()} $\mu$ events)", fontsize=10)


def plot_kinematics(paramreco, out, bins, cc_only):
    kin = true_kinematics(paramreco)
    kin_swap = true_kinematics(paramreco, apply_shifts=True)
    is_cc = paramreco["isCC"].astype(bool)
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    pdg = paramreco["LepPDG"]

    general_masks = [("CC", is_cc)] if cc_only else [("CC", is_cc), ("NC", ~is_cc)]
    muon_masks = [(r"$\mu^-$", pdg == 13), (r"$\mu^+$", pdg == -13)]

    ncols = 4
    n_panels = len(PANELS) + 1 + len(REL_PANELS)  # + shifts vs E_mu + relative shifts
    nrows = int(np.ceil(n_panels / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.5 * ncols, 3.8 * nrows))
    axes = axes.ravel()
    for ax, (key, xlabel, muon_only) in zip(axes, PANELS):
        hist_panel(ax, kin[key], muon_masks if muon_only else general_masks, bins, xlabel,
                   values_shifted=kin_swap[key] if key in SHIFTED_KEYS else None)
    shift_panel(axes[len(PANELS)], kin, kin_swap, paramreco["LepE"].astype(np.float64), is_mu)
    for ax, (key, xlabel, ylabel, sign) in zip(axes[len(PANELS) + 1:], REL_PANELS):
        rel_shift_panel(ax, kin[key], kin_swap[key], is_mu, xlabel, ylabel, sign)
    for ax in axes[n_panels:]:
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
