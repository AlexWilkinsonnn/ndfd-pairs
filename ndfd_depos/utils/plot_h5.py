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
Two mu -> e swap choices (exact shifts, only true muon events change; see true_kinematics):
  same lepton 3-momentum (dashed):  omega, Q2, W change, q-vector unchanged
  same lepton energy (dotted):      q-vector (|q|), Q2, W change, omega unchanged
Either way the hadronic system (visible hadrons and/or nuclear remnant) must absorb the lepton 4-momentum
change (p_mu - p_e); how it is shared is a separate choice, not made here (these are lepton-side shifts only).
Both are overlaid on the histograms of the variables they change.
Figure 1 (--out) also has the same-p shifts (d_omega, d_W, -d_Q2) vs true E_mu and the relative shifts
d_omega/omega, -d_Q2/Q2, d_W/W vs omega, Q2, W (muon events only, log-log), and the energy shift
Delta = E_mu - E_e overlaid with the missing energy E_miss = E_nu - E_mu - sum(E_had), E_had = kinetic
energy for nucleons and total energy for other hadrons (primaries, no leptons/nuclear remnant).
Figure 2 (<out>_swapE.png), same-E swap: dp = |p_e| - |p_mu| and |d|q||, |dW|, |dQ2| vs E_mu; relative
|d|q||/|q|, |dQ2|/Q2, |dW|/W; and |dp| overlaid with the target-nucleon (Fermi) momentum proxy
|p_miss| = |sum of final-state hadron momenta (primaries, no leptons/nuclear remnant) - q|.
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

PARAMRECO_COLS = ("Ev", "LepE", "LepPDG", "isCC", "mode", "Q2", "W",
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

# the two mu -> e swap choices, and the variables each one changes (the others are drawn only once)
#   "p": same lepton 3-momentum -> lepton energy drops by Delta, omega goes up by Delta, q-vector unchanged
#   "E": same lepton energy     -> lepton |p| grows by dp (same direction), q-vector changes, omega unchanged
SWAP_STYLES = {"p": ("--", r"$\mu\to e$, same $\vec p_\ell$"),
               "E": (":", r"$\mu\to e$, same $E_\ell$")}
SHIFTED_KEYS = {"p": ("omega", "Q2", "W"), "E": ("q3", "Q2", "W")}


def lepton_swap_shifts(paramreco):
    """Exact (no E >> m approximation) lepton changes for a mu -> e swap, muon events only (0 otherwise):
        delta = E_mu - E_e at fixed |p| = (m_mu^2 - m_e^2) / (E_mu + E_e)       [swap "p"]
        dp    = |p_e| - |p_mu| at fixed E = (m_mu^2 - m_e^2) / (|p_e| + |p_mu|)  [swap "E"]
    plus the unit lepton direction (3, n). |p_mu| is taken from LepE (= sqrt(E^2 - m_mu^2)) so that both
    shifts are consistent with LepE; clips guard float32 LepE slightly below m_mu."""
    elep = paramreco["LepE"].astype(np.float64)
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    p_mu = np.sqrt(np.clip(elep**2 - M_MU**2, 0., None))
    e_e = np.sqrt(p_mu**2 + M_E**2)                       # electron with the muon's momentum
    p_e = np.sqrt(np.clip(elep**2 - M_E**2, 0., None))     # electron with the muon's energy
    delta = np.where(is_mu, (M_MU**2 - M_E**2) / (elep + e_e), 0.)
    dp = np.where(is_mu, (M_MU**2 - M_E**2) / (p_e + p_mu), 0.)
    lep = np.stack([paramreco[f"LepMom{c}"].astype(np.float64) for c in "XYZ"])
    norm = np.linalg.norm(lep, axis=0)
    phat = lep / np.where(norm > 0, norm, np.nan)
    return delta, dp, phat


def true_kinematics(paramreco, apply_shifts=False, swap="p"):
    """Derived true kinematic variables (GeV) from nd_paramreco columns.

    If apply_shifts = True, the variables are recomputed after swapping the muon with an electron
    (neutrino unchanged; only true muon events, |LepPDG| == 13, change). Exact, see lepton_swap_shifts.
    swap = "p": electron with the SAME 3-momentum -> q-vector unchanged, lepton energy drops by Delta:
        omega' = omega + Delta
        Q2'    = |q|^2 - omega'^2 = Q2 - 2 omega Delta - Delta^2
        W'^2   = M^2 + 2 M omega' - Q2' = W^2 + 2 Delta (M + omega) + Delta^2
    swap = "E": electron with the SAME energy -> |p_lep| grows by dp along the lepton direction p^:
        omega' = omega
        q'     = q - dp p^
        Q2'    = Q2 + (|q'|^2 - |q|^2)
        W'^2   = W^2 - (|q'|^2 - |q|^2)
    In both cases the hadronic side (visible hadrons and/or nuclear remnant, in any proportion: a separate
    choice, not made here) must absorb the lepton 4-momentum change p_mu - p_e: (Delta, 0) for "p",
    (0, -dp p^) for "E". W here is the invariant mass of q (target nucleon at rest), as in the CAF.
    Q2 and W are shifted from the CAF values (not recomputed) so the unswapped ones are exactly the CAF's.
    """
    if swap not in SHIFTED_KEYS:
        raise ValueError(f"swap must be one of {tuple(SHIFTED_KEYS)}, got {swap!r}")
    ev, elep = paramreco["Ev"].astype(np.float64), paramreco["LepE"].astype(np.float64)
    q = np.stack([(paramreco[f"NuMom{c}"] - paramreco[f"LepMom{c}"]).astype(np.float64) for c in "XYZ"])
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    gamma_mu = np.where(is_mu, elep / M_MU, np.nan)

    omega = ev - elep
    q3 = np.linalg.norm(q, axis=0)
    q2 = paramreco["Q2"].astype(np.float64)
    w = paramreco["W"].astype(np.float64)
    if apply_shifts:
        delta, dp, phat = lepton_swap_shifts(paramreco)
        if swap == "p":
            w2 = w**2 + 2. * delta * (M_NUCLEON + omega) + delta**2
            q2 = q2 - 2. * omega * delta - delta**2
            omega = omega + delta
        else:
            q_new = q - dp * np.nan_to_num(phat)  # dp = 0 for non-muon events
            q3_new = np.linalg.norm(q_new, axis=0)
            d_q3sq = q3_new**2 - q3**2
            w2 = w**2 - d_q3sq
            q2 = q2 + d_q3sq
            q3 = q3_new
        with np.errstate(invalid="ignore"):
            w = np.sqrt(w2)  # NaN where the CAF W was NaN or W'^2 < 0

    return {
        "Ev": ev,
        "omega": omega,
        "q3": q3,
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

def hist_panel(ax, values, masks, bins, xlabel, shifted=()):
    """Step histograms of values for each (label, mask); range from the finite values' 0.5-99.5 percentiles.
    shifted: list of (values_shifted, linestyle, tag), each drawn on top in the same colour and binning."""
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
        for values_shifted, ls, tag in shifted:
            vs = values_shifted[np.isfinite(values_shifted) & m]
            ax.hist(vs, bins=bins, range=(lo, hi), histtype="step", lw=1.5, ls=ls,
                    color=patches[0].get_edgecolor(), label=f"{label}, {tag}")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("events / bin")
    ax.legend(fontsize=8)


def shift_series(kin, kin_swap, swap, dp=None):
    """(label, positive shift) pairs for shift_panel.
    swap "p": signs are fixed (omega, W go up; Q2 goes down) -> d_omega, d_W, -d_Q2.
    swap "E": signs depend on the event (q.p^ can be either sign) -> magnitudes, plus the lepton dp."""
    if swap == "p":
        return [
            (r"$\Delta\omega$ [GeV]", kin_swap["omega"] - kin["omega"]),
            (r"$\Delta W$ [GeV]", kin_swap["W"] - kin["W"]),
            (r"$-\Delta Q^2$ [GeV$^2$]", -(kin_swap["Q2"] - kin["Q2"])),
        ]
    return [
        (r"$\delta p = |\vec p_e| - |\vec p_\mu|$ [GeV]", dp),
        (r"$|\Delta|\vec q||$ [GeV]", np.abs(kin_swap["q3"] - kin["q3"])),
        (r"$|\Delta W|$ [GeV]", np.abs(kin_swap["W"] - kin["W"])),
        (r"$|\Delta Q^2|$ [GeV$^2$]", np.abs(kin_swap["Q2"] - kin["Q2"])),
    ]


def shift_panel(ax, series, e_mu, is_mu, swap):
    """Size of the mu -> e swap shifts vs true muon energy (muon events only), log-log."""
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
    ax.set_title(rf"shifts vs $E_\mu$ ({SWAP_STYLES[swap][1]})", fontsize=10)
    ax.legend(fontsize=8, markerscale=4)


# per swap: (key, x label, y label, sign); sign makes the relative change positive for the log axis,
# None = take the magnitude (sign varies event by event)
REL_PANELS = {
    "p": [
        ("omega", r"true $\omega$ [GeV]", r"$\Delta\omega / \omega$", +1),
        ("Q2", r"true $Q^2$ [GeV$^2$]", r"$-\Delta Q^2 / Q^2$", -1),
        ("W", r"true $W$ [GeV]", r"$\Delta W / W$", +1),
    ],
    "E": [
        ("q3", r"true $|\vec q|$ [GeV]", r"$|\Delta|\vec q|| / |\vec q|$", None),
        ("Q2", r"true $Q^2$ [GeV$^2$]", r"$|\Delta Q^2| / Q^2$", None),
        ("W", r"true $W$ [GeV]", r"$|\Delta W| / W$", None),
    ],
}


def rel_shift_panel(ax, x, x_swap, is_mu, xlabel, ylabel, sign):
    """Relative mu -> e shift (x_swap - x)/x vs the nominal x, muon events only, log-log."""
    d = x_swap - x
    d = np.abs(d) if sign is None else sign * d
    rel = d / np.where(x != 0, x, np.nan)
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


GENIE_MODE_QE = 1  # nd_paramreco.mode = GENIE ScatteringTypeId (kScQuasiElastic = 1)


NUCLEON_PDGS = (2212, 2112)


def missing_kinematics(files):
    """Per-event missing momentum and missing energy (GeV), aligned with load_dataset("nd_paramreco", files, ...)
    (same file and row order):
        p_miss = sum(final-state hadron momenta) - q                           shape (3, n)
        E_miss = E_nu - E_lep - sum(E_had),  E_had = kinetic energy T = E - m for nucleons (p, n),
                                             total energy E for every other hadron (pi, K, gamma, ...)

    q = p_nu - p_lep from nd_paramreco; hadrons from `primaries` (GENIE status-1 particles, MeV):
    every row that is not a lepton (|pdg| 11..16) and not a nucleus / GENIE pseudo-particle
    (|pdg| >= 1e9, i.e. the nuclear remnant). Both are in the same (unrotated) GENIE frame.
    For a single-nucleon knockout with no FSI, p_miss is the initial (Fermi) nucleon momentum and E_miss the
    removal energy (separation + residual-nucleus recoil/excitation); with FSI, 2p2h, pion production or a
    remnant recoil they are only the usual missing-momentum / missing-energy proxies.
    Returns (p_miss, e_miss, n_had); None if a file has no `primaries`."""
    p_miss_all, e_miss_all, n_had_all = [], [], []
    n_unmatched, lep_dev = 0, []
    for fname in files:
        with h5py.File(fname, "r") as fin:
            if "primaries" not in fin:
                print(f"note: {fname} has no primaries dataset, skipping the missing p / E panels")
                return None
            pr = fin["nd_paramreco"][:]
            prim = fin["primaries"][:]
        ev = pr["eventID"].astype(np.int64)
        if len(np.unique(ev)) != len(ev):
            print(f"WARNING: {fname}: duplicate eventIDs in nd_paramreco, hadron sums will be wrong")
        q = np.stack([(pr[f"NuMom{c}"] - pr[f"LepMom{c}"]).astype(np.float64) for c in "XYZ"])

        pev = prim["eventID"].astype(np.int64)
        apdg = np.abs(prim["pdg"].astype(np.int32))  # u4 wrap -> signed
        p = np.stack([prim[f"p{i}_MeV"].astype(np.float64) for i in range(3)]) * 1e-3  # GeV
        e = prim["p3_MeV"].astype(np.float64) * 1e-3                                     # GeV
        mass = np.sqrt(np.clip(e**2 - (p**2).sum(axis=0), 0., None))
        e_had = np.where(np.isin(apdg, NUCLEON_PDGS), e - mass, e)  # T for nucleons, E otherwise

        order = np.argsort(ev)
        pos = np.clip(np.searchsorted(ev[order], pev), 0, len(ev) - 1)
        matched = ev[order][pos] == pev
        row = order[pos]
        n_unmatched += np.sum(~matched)

        had = matched & ~((apdg >= 11) & (apdg <= 16)) & (apdg < 1000000000)
        sum_had = np.zeros((3, len(ev)))
        for k in range(3):
            np.add.at(sum_had[k], row[had], p[k, had])
        n_had_all.append(np.bincount(row[had], minlength=len(ev)))
        p_miss_all.append(sum_had - q)
        sum_e = np.zeros(len(ev))
        np.add.at(sum_e, row[had], e_had[had])
        e_miss_all.append(pr["Ev"].astype(np.float64) - pr["LepE"].astype(np.float64) - sum_e)

        # sanity check: the muon in primaries must be the CAF lepton (same GENIE record and frame)
        mu = matched & (apdg == 13)
        r_mu, i_mu = np.unique(row[mu], return_index=True)
        single = np.bincount(row[mu], minlength=len(ev))[r_mu] == 1
        lep = np.stack([pr[f"LepMom{c}"].astype(np.float64) for c in "XYZ"])
        idx = np.flatnonzero(mu)[i_mu][single]
        lep_dev.append(np.abs(p[:, idx] - lep[:, r_mu[single]]).max(axis=0) if idx.size else np.zeros(0))

    if n_unmatched:
        print(f"WARNING: {n_unmatched} primaries rows with no nd_paramreco event (ignored)")
    lep_dev = np.concatenate(lep_dev)
    if lep_dev.size:
        print(f"check: max |p_mu(primaries) - LepMom(CAF)| = {1e3 * lep_dev.max():.3f} MeV "
              f"over {lep_dev.size} events (should be ~0)")
    return np.concatenate(p_miss_all, axis=1), np.concatenate(e_miss_all), np.concatenate(n_had_all)


def missing_panel(ax, miss, shift, sel, is_qe, bins, miss_label, shift_label, xlabel, title):
    """Histogram of a missing quantity (all selected events and QE only) vs the lepton-swap shift,
    in MeV or MeV/c (inputs in GeV), log-log. Non-positive values cannot be drawn: their count is printed."""
    edges = np.geomspace(0.1, 3000., bins + 1)
    series = [
        (1e3 * miss[sel], "-", rf"{miss_label}, all $\mu$ CC"),
        (1e3 * miss[sel & is_qe], "-", rf"{miss_label}, QE only"),
        (1e3 * shift[sel], "--", shift_label),
    ]
    for v, ls, label in series:
        v = v[np.isfinite(v)]
        n_nonpos = np.sum(v <= 0)
        if n_nonpos:
            print(f"note: {title}: {n_nonpos} of {v.size} entries of '{label}' are <= 0, not shown (log axis)")
        v = v[v > 0]
        if v.size:
            ax.hist(v, bins=edges, histtype="step", lw=1.5, ls=ls, label=f"{label} ({v.size}, med {np.median(v):.1f})")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("events / bin")
    ax.set_title(title, fontsize=9)
    ax.legend(fontsize=7)


def plot_kinematics(paramreco, out, bins, cc_only, files):
    kin = true_kinematics(paramreco)
    kin_sw = {s: true_kinematics(paramreco, apply_shifts=True, swap=s) for s in SWAP_STYLES}
    delta, dp, _ = lepton_swap_shifts(paramreco)
    is_cc = paramreco["isCC"].astype(bool)
    is_mu = np.abs(paramreco["LepPDG"]) == 13
    pdg = paramreco["LepPDG"]
    e_mu = paramreco["LepE"].astype(np.float64)

    general_masks = [("CC", is_cc)] if cc_only else [("CC", is_cc), ("NC", ~is_cc)]
    muon_masks = [(r"$\mu^-$", pdg == 13), (r"$\mu^+$", pdg == -13)]

    # --- figure 1: kinematics with both swaps overlaid + same-p swap shifts
    ncols = 4
    miss = missing_kinematics(files)
    sel_had = is_mu & (miss[2] > 0) if miss is not None else None
    is_qe = paramreco["mode"] == GENIE_MODE_QE
    n_panels = len(PANELS) + 1 + len(REL_PANELS["p"]) + 1  # + shifts vs E_mu + relative shifts + E_miss
    nrows = int(np.ceil(n_panels / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.5 * ncols, 3.8 * nrows))
    axes = axes.ravel()
    for ax, (key, xlabel, muon_only) in zip(axes, PANELS):
        shifted = [(kin_sw[s][key], *SWAP_STYLES[s]) for s in SWAP_STYLES if key in SHIFTED_KEYS[s]]
        hist_panel(ax, kin[key], muon_masks if muon_only else general_masks, bins, xlabel, shifted)
    shift_panel(axes[len(PANELS)], shift_series(kin, kin_sw["p"], "p"), e_mu, is_mu, "p")
    for ax, (key, xlabel, ylabel, sign) in zip(axes[len(PANELS) + 1:], REL_PANELS["p"]):
        rel_shift_panel(ax, kin[key], kin_sw["p"][key], is_mu, xlabel, ylabel, sign)
    ax_e = axes[n_panels - 1]
    if miss is None:
        ax_e.text(0.5, 0.5, "no primaries dataset", ha="center", va="center", transform=ax_e.transAxes)
    else:
        missing_panel(ax_e, miss[1], delta, sel_had, is_qe, bins,
                      r"$E_{miss}$", r"$\Delta E = E_\mu - E_e$, swap at same $\vec p_\ell$", "energy [MeV]",
                      r"$E_{miss} = E_\nu - E_\mu - \sum E_{had}$ ($E_{had} = T$ for p, n; $E$ otherwise)")
    for ax in axes[n_panels:]:
        ax.axis("off")

    n_nan_w = np.sum(~np.isfinite(kin["W"]))
    fig.suptitle(f"True kinematics from nd_paramreco ({len(is_cc)} events, {is_mu.sum()} with a muon)")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    print(f"saved {out}")
    if n_nan_w:
        print(f"note: {n_nan_w} events with non-finite W (sqrt of negative W^2) not plotted")

    # --- figure 2: same-E swap shifts + Fermi momentum comparison
    fig, axes = plt.subplots(2, 3, figsize=(4.8 * 3, 3.9 * 2))
    axes = axes.ravel()
    shift_panel(axes[0], shift_series(kin, kin_sw["E"], "E", dp), e_mu, is_mu, "E")
    for ax, (key, xlabel, ylabel, sign) in zip(axes[1:4], REL_PANELS["E"]):
        rel_shift_panel(ax, kin[key], kin_sw["E"][key], is_mu, xlabel, ylabel, sign)
    if miss is None:
        axes[4].text(0.5, 0.5, "no primaries dataset", ha="center", va="center", transform=axes[4].transAxes)
    else:
        missing_panel(axes[4], np.linalg.norm(miss[0], axis=0), dp, sel_had, is_qe, bins,
                      r"$|\vec p_{miss}|$", r"$\delta p = |\vec p_e| - |\vec p_\mu|$, swap at same $E_\ell$",
                      "momentum [MeV/c]", r"$\vec p_{miss} = \sum \vec p_{had} - \vec q$")
    axes[5].axis("off")
    fig.suptitle(r"$\mu\to e$ swap at the same lepton energy ($\omega$ unchanged, $\vec q$ changes by "
                 r"$-\delta p\,\hat p_\ell$)")
    fig.tight_layout()
    stem, dot, ext = out.rpartition(".")
    out_e = f"{stem}_swapE.{ext}" if dot else f"{out}_swapE"
    fig.savefig(out_e, dpi=150)
    print(f"saved {out_e}")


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
    plot_kinematics(paramreco, args.out, args.bins, args.cc_only, args.files)


if __name__ == "__main__":
    sys.exit(main())
