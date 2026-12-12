#!/usr/bin/env python3
"""
Swap the primary muon of GENIE rootracker (gRooTracker, from `gntpc -f rootracker`) events with an electron.

Usage:
  python lepton_swap_rootracker.py IN.gtrac.root OUT.gtrac.root [--conserve E|p] [--fraction_missing 1]

For every event whose primary lepton is a muon (|pdg| == 13):
  - lepton pdg +-13 -> +-11, incoming neutrino pdg +-14 -> +-12, and "nu:+-14;" -> "nu:+-12;" in EvtCode;
  - the lepton direction is kept and, depending on --conserve:
      E (default): same lepton energy  -> |p_e| = sqrt(E^2 - m_e^2), the lepton momentum grows by dp
      p          : same lepton momentum -> E_e = sqrt(|p|^2 + m_e^2), the lepton energy drops by Delta
  - the lepton 4-momentum change d = p_mu - p_e ((0, -dp p^) for E, (Delta, 0) for p) must go to the
    hadronic side. --fraction_missing f: a fraction f is lost to the nuclear remnant (StdHepStatus 15, not
    tracked by edep-sim), 1 - f goes to the final-state hadrons. Only f = 1 is implemented for now.
    If an event has no remnant entry (e.g. a free-nucleon target), d is left unbalanced and flagged.
Other events (NC, nu_e CC, ...) are copied unchanged.

The output has the same gRooTracker tree (all branches) plus a small tree (default "LeptonSwap"), one entry per
event, with what was done: swapped flag, original lepton/neutrino pdg, original and new lepton 4-momentum, d,
the remnant index that absorbed it (-1 if none).

GENIE conventions used: StdHepP4 = (px, py, pz, E) in GeV (the unit is checked from the muon mass of the first
swapped event, so MeV inputs such as NEUT's nRooTracker also work); status 0 = initial state, 1 = stable final state,
15 = final-state nuclear remnant; the primary lepton is the status-1 lepton whose first mother (StdHepFm) is
the incoming neutrino.

Needs PyROOT (EvtCode / EvtFlags are TObjString / TBits branches, which uproot cannot write).
"""
import argparse
import os
import sys

import numpy as np

M_E = 0.0005109989461  # GeV
M_MU = 0.1056583755  # GeV, only used to check the energy unit of the input

NMAX = 4000  # >= GENIE's kNPmax (250); buffers just need to be larger than any StdHepN
STATUS_INITIAL = 0
STATUS_FINAL = 1
STATUS_REMNANT = 15
NU_SWAP = {14: 12, -14: -12}
LEP_SWAP = {13: 11, -13: -11}


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("infile")
    ap.add_argument("outfile")
    ap.add_argument("--conserve", choices=("E", "p"), default="E",
                    help="lepton quantity kept in the swap: E (energy, default) or p (3-momentum)")
    ap.add_argument("--fraction_missing", type=float, default=1.,
                    help="fraction (0-1) of the lepton 4-momentum change lost to the nuclear remnant; "
                         "the rest goes to the hadrons (only 1 is implemented)")
    ap.add_argument("--tree", default="gRooTracker", help="input/output tree name (default gRooTracker)")
    ap.add_argument("--info_tree", default="LeptonSwap", help="name of the per-event swap-info tree")
    ap.add_argument("-n", "--max_events", type=int, default=-1, help="process only the first N events")
    args = ap.parse_args()
    if not 0. <= args.fraction_missing <= 1.:
        ap.error("--fraction_missing must be in [0, 1]")
    if args.fraction_missing != 1.:
        ap.error("--fraction_missing != 1 (sharing with the hadrons) is not implemented yet")
    if os.path.abspath(args.infile) == os.path.abspath(args.outfile):
        ap.error("output file must differ from the input file")
    return args


def find_primary_lepton(n, pdg, status, fm):
    """(neutrino index, primary lepton index) or (-1, -1)."""
    nu = -1
    for i in range(n):
        if status[i] == STATUS_INITIAL and abs(pdg[i]) in (12, 14, 16):
            nu = i
            break
    if nu < 0:
        return -1, -1
    for i in range(n):
        if status[i] == STATUS_FINAL and fm[i] == nu and 11 <= abs(pdg[i]) <= 16:
            return nu, i
    return nu, -1


def energy_unit_scale(p4):
    """1 if the muon 4-momentum is in GeV (GENIE gntpc), 1000 if in MeV (e.g. NEUT); None if neither."""
    m = np.sqrt(max(p4[3]**2 - p4[:3] @ p4[:3], 0.))
    for scale in (1., 1000.):
        if abs(m / scale - M_MU) < 0.01 * M_MU:
            return scale
    return None


def swapped_lepton_p4(p4, conserve, m_e):
    """New (electron) 4-momentum with the same direction; conserve = "E" or "p"."""
    p3 = p4[:3]
    pmag = np.sqrt(p3 @ p3)
    if conserve == "E":
        e_new = p4[3]
        p_new = np.sqrt(max(e_new**2 - m_e**2, 0.))
    else:
        p_new = pmag
        e_new = np.sqrt(pmag**2 + m_e**2)
    out = np.empty(4)
    out[:3] = p3 * (p_new / pmag) if pmag > 0 else 0.
    out[3] = e_new
    return out


def main():
    args = parse_args()
    import ROOT  # imported here so --help works without ROOT
    ROOT.gROOT.SetBatch(True)

    fin = ROOT.TFile.Open(args.infile)
    if not fin or fin.IsZombie():
        sys.exit(f"ERROR: cannot open {args.infile}")
    tin = fin.Get(args.tree)
    if not tin:
        sys.exit(f"ERROR: no tree {args.tree} in {args.infile} (keys: {[k.GetName() for k in fin.GetListOfKeys()]})")

    # bind the branches we read/modify to numpy buffers; the clone shares these addresses
    n_buf = np.zeros(1, dtype=np.int32)
    pdg = np.zeros(NMAX, dtype=np.int32)
    status = np.zeros(NMAX, dtype=np.int32)
    fm = np.zeros(NMAX, dtype=np.int32)
    p4 = np.zeros((NMAX, 4), dtype=np.float64)
    tin.SetBranchAddress("StdHepN", n_buf)
    tin.SetBranchAddress("StdHepPdg", pdg)
    tin.SetBranchAddress("StdHepStatus", status)
    tin.SetBranchAddress("StdHepFm", fm)
    tin.SetBranchAddress("StdHepP4", p4)
    has_code = bool(tin.GetBranch("EvtCode"))

    fout = ROOT.TFile(args.outfile, "RECREATE")
    tout = tin.CloneTree(0)

    # per-event swap info
    info = ROOT.TTree(args.info_tree, f"mu->e lepton swap, conserve {args.conserve}, "
                                       f"fraction_missing {args.fraction_missing}")
    b_i = {k: np.zeros(1, dtype=np.int32) for k in
           ("entry", "swapped", "lep_index", "nu_pdg_orig", "lep_pdg_orig", "remnant_index", "unbalanced")}
    b_d = {k: np.zeros(4, dtype=np.float64) for k in ("lep_p4_orig", "lep_p4_new", "d_p4")}
    for k, v in b_i.items():
        info.Branch(k, v, f"{k}/I")
    for k, v in b_d.items():
        info.Branch(k, v, f"{k}[4]/D")
    conserve_str = ROOT.TNamed("conserve", args.conserve)
    frac_str = ROOT.TNamed("fraction_missing", repr(args.fraction_missing))

    n_tot = tin.GetEntries() if args.max_events < 0 else min(args.max_events, tin.GetEntries())
    scale = None  # 1 (GeV) or 1000 (MeV), from the first muon
    counts = {"swapped": 0, "not_muon": 0, "no_lepton": 0, "no_remnant": 0, "code_not_updated": 0}
    for ient in range(n_tot):
        tin.GetEntry(ient)
        n = int(n_buf[0])
        if n > NMAX:
            sys.exit(f"ERROR: entry {ient} has StdHepN = {n} > NMAX = {NMAX}")
        for v in b_i.values():
            v[0] = -1
        for v in b_d.values():
            v[:] = 0.
        b_i["entry"][0] = ient
        b_i["swapped"][0] = 0
        b_i["unbalanced"][0] = 0

        nu, lep = find_primary_lepton(n, pdg, status, fm)
        if lep < 0:
            counts["no_lepton"] += 1
        else:
            b_i["lep_index"][0] = lep
            b_i["nu_pdg_orig"][0] = pdg[nu]
            b_i["lep_pdg_orig"][0] = pdg[lep]
        if lep >= 0 and int(pdg[lep]) in LEP_SWAP and int(pdg[nu]) in NU_SWAP:
            old = p4[lep].copy()
            if scale is None:  # unit fixed by the first muon: GeV for GENIE, MeV for NEUT
                scale = energy_unit_scale(old)
                if scale is None:
                    sys.exit(f"ERROR: entry {ient}: muon invariant mass {np.sqrt(max(old[3]**2 - old[:3] @ old[:3], 0.))} "
                             f"is neither {M_MU} (GeV) nor {1e3 * M_MU} (MeV)")
                print(f"energy unit of StdHepP4: {'GeV' if scale == 1. else 'MeV'}")
            new = swapped_lepton_p4(old, args.conserve, M_E * scale)
            d = old - new  # what the hadronic side must absorb
            p4[lep] = new
            pdg[lep] = LEP_SWAP[int(pdg[lep])]
            nu_old = int(pdg[nu])
            pdg[nu] = NU_SWAP[nu_old]

            # fraction_missing (== 1 for now) of d goes to the nuclear remnant
            rem = next((i for i in range(n) if status[i] == STATUS_REMNANT), -1)
            if rem >= 0:
                p4[rem] += args.fraction_missing * d
            else:
                counts["no_remnant"] += 1
                b_i["unbalanced"][0] = 1

            if has_code:
                code = str(tin.EvtCode.GetString())
                new_code = code.replace(f"nu:{nu_old};", f"nu:{NU_SWAP[nu_old]};", 1)
                if new_code == code:
                    counts["code_not_updated"] += 1
                tin.EvtCode.SetString(new_code)

            b_i["swapped"][0] = 1
            b_i["remnant_index"][0] = rem
            b_d["lep_p4_orig"][:] = old
            b_d["lep_p4_new"][:] = new
            b_d["d_p4"][:] = d
            counts["swapped"] += 1
        elif lep >= 0:
            counts["not_muon"] += 1

        tout.Fill()
        info.Fill()

    fout.cd()
    tout.Write()
    info.Write()
    conserve_str.Write()
    frac_str.Write()
    fout.Close()
    fin.Close()

    print(f"processed {n_tot} events from {args.infile} (tree {args.tree}), conserve {args.conserve}, "
          f"fraction_missing {args.fraction_missing}")
    print(f"  swapped mu -> e:            {counts['swapped']}")
    print(f"  unchanged (lepton not mu):  {counts['not_muon']}")
    print(f"  unchanged (no lepton found): {counts['no_lepton']}")
    if counts["no_remnant"]:
        print(f"  WARNING: {counts['no_remnant']} swapped events have no remnant (status 15): left unbalanced "
              f"(flag 'unbalanced' in {args.info_tree})")
    if counts["code_not_updated"]:
        print(f"  WARNING: {counts['code_not_updated']} swapped events with no 'nu:+-14;' in EvtCode (not updated)")
    print(f"saved {args.outfile}")


if __name__ == "__main__":
    sys.exit(main())
