#!/usr/bin/env python3
"""
Swap the primary muon of rootracker events (GENIE gRooTracker from `gntpc -f rootracker`, or NEUT nRooTracker)
with an electron.

Usage:
  python lepton_swap_rootracker.py IN.root OUT.root [--generator GENIE|NEUT] [--conserve E|p] [--fraction_missing 1]

For every event whose primary lepton is a muon (|pdg| == 13):
  - lepton pdg +-13 -> +-11, incoming neutrino pdg +-14 -> +-12 (GENIE: also "nu:+-14;" -> "nu:+-12;" in EvtCode);
  - the lepton direction is kept and, depending on --conserve:
      E (default): same lepton energy  -> |p_e| = sqrt(E^2 - m_e^2), the lepton momentum grows by dp
      p          : same lepton momentum -> E_e = sqrt(|p|^2 + m_e^2), the lepton energy drops by Delta
  - the lepton 4-momentum change d = p_mu - p_e ((0, -dp p^) for E, (Delta, 0) for p) must go to the
    hadronic side. --fraction_missing f: a fraction f is lost to the nuclear remnant (not tracked by edep-sim),
    1 - f goes to the final-state hadrons. Only f = 1 is implemented for now.
      GENIE: d is added to the remnant entry (StdHepStatus 15). If an event has none (e.g. a free-nucleon
             target), d is left unbalanced and flagged.
      NEUT:  the record has no remnant entry, so d is not written in the event record (it is lost, as the
             remnant would be) and is only stored in the swap-info tree; such events are flagged unbalanced.
Other events (NC, nu_e CC, ...) are copied unchanged.

The output has the same rootracker tree (all branches) plus a small tree (default "LeptonSwap"), one entry per
event, with what was done: swapped flag, original lepton/neutrino pdg, original and new lepton 4-momentum, d,
the remnant index that absorbed it (-1 if none), unbalanced flag (1 if d was not added to any entry).

Generator conventions (see GENERATORS):
  both:  StdHepP4 = (px, py, pz, E); status 0 = initial state, 1 = stable final state.
  GENIE: tree gRooTracker, GeV, remnant status 15, EvtCode = "nu:14;tgt:...;proc:..." (neutrino pdg inside);
         primary lepton = status-1 lepton whose first mother (StdHepFm) is the incoming neutrino.
  NEUT:  NEUT has no rootracker writer; nRooTracker files come from NEUT -> rootracker converters: GeV (older
         converters MeV, so the unit is taken from the muon mass), no remnant entry (in NEUT's own NuHepMC output
         the remnant has no 4-momentum), StdHepFm not filled (primary lepton = first status-1 lepton),
         EvtCode = NEUT mode number (flavour independent, unchanged).
The energy unit is checked against the muon mass of the first swapped event.

Needs PyROOT (EvtCode / EvtFlags are TObjString / TBits branches, which uproot cannot write).
"""
import argparse
import os
import sys

import numpy as np

M_E = 0.0005109989461  # GeV
M_MU = 0.1056583755  # GeV, only used to check the energy unit of the input

GENERATORS = {
    # tree: rootracker tree name; scale: StdHepP4 unit / GeV (None: from the muon mass of the first swapped event);
    # remnant_status: status of the nuclear remnant entry (None: not in the record);
    # nu_in_evtcode: EvtCode contains "nu:<pdg>;"; use_mother: StdHepFm is filled (primary lepton = status-1
    # lepton whose first mother is the neutrino), otherwise the primary lepton is the first status-1 lepton
    "GENIE": dict(tree="gRooTracker", scale=1., remnant_status=15, nu_in_evtcode=True, use_mother=True),
    # NEUT has no rootracker writer: nRooTracker files come from NEUT -> rootracker converters, which write GeV
    # (older ones MeV), no remnant entry (NEUT's own NuHepMC remnant has no 4-momentum) and no StdHepFm
    "NEUT": dict(tree="nRooTracker", scale=None, remnant_status=None, nu_in_evtcode=False, use_mother=False),
}

NMAX = 4000  # >= GENIE's kNPmax (250); buffers just need to be larger than any StdHepN
STATUS_INITIAL = 0
STATUS_FINAL = 1
NU_SWAP = {14: 12, -14: -12}
LEP_SWAP = {13: 11, -13: -11}


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("infile")
    ap.add_argument("outfile")
    ap.add_argument("--generator", choices=tuple(GENERATORS), default="GENIE",
                    help="generator that made the rootracker file (default GENIE)")
    ap.add_argument("--conserve", choices=("E", "p"), default="E",
                    help="lepton quantity kept in the swap: E (energy, default) or p (3-momentum)")
    ap.add_argument("--fraction_missing", type=float, default=1.,
                    help="fraction (0-1) of the lepton 4-momentum change lost to the nuclear remnant; "
                         "the rest goes to the hadrons (only 1 is implemented)")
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


def find_primary_lepton(n, pdg, status, fm, use_mother):
    """(neutrino index, primary lepton index) or (-1, -1). use_mother: require StdHepFm == neutrino index,
    otherwise take the first status-1 lepton."""
    nu = -1
    for i in range(n):
        if status[i] == STATUS_INITIAL and abs(pdg[i]) in (12, 14, 16):
            nu = i
            break
    if nu < 0:
        return -1, -1
    for i in range(n):
        if status[i] == STATUS_FINAL and 11 <= abs(pdg[i]) <= 16 and (not use_mother or fm[i] == nu):
            return nu, i
    return nu, -1


def invariant_mass(p4):
    return np.sqrt(max(p4[3]**2 - p4[:3] @ p4[:3], 0.))


def unit_scale_from_muon(p4):
    """1 if the muon 4-momentum is in GeV, 1000 if in MeV; None if neither."""
    m = invariant_mass(p4)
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
    gen = GENERATORS[args.generator]
    import ROOT  # imported here so --help works without ROOT
    ROOT.gROOT.SetBatch(True)

    fin = ROOT.TFile.Open(args.infile)
    if not fin or fin.IsZombie():
        sys.exit(f"ERROR: cannot open {args.infile}")
    tin = fin.Get(gen["tree"])
    if not tin:
        sys.exit(f"ERROR: no tree {gen['tree']} ({args.generator}) in {args.infile} "
                 f"(keys: {[k.GetName() for k in fin.GetListOfKeys()]}); wrong --generator?")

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
    update_code = gen["nu_in_evtcode"] and bool(tin.GetBranch("EvtCode"))

    fout = ROOT.TFile(args.outfile, "RECREATE")
    tout = tin.CloneTree(0)

    # per-event swap info
    info = ROOT.TTree(args.info_tree, f"mu->e lepton swap, {args.generator}, conserve {args.conserve}, "
                                       f"fraction_missing {args.fraction_missing}")
    b_i = {k: np.zeros(1, dtype=np.int32) for k in
           ("entry", "swapped", "lep_index", "nu_pdg_orig", "lep_pdg_orig", "remnant_index", "unbalanced")}
    b_d = {k: np.zeros(4, dtype=np.float64) for k in ("lep_p4_orig", "lep_p4_new", "d_p4")}
    for k, v in b_i.items():
        info.Branch(k, v, f"{k}/I")
    for k, v in b_d.items():
        info.Branch(k, v, f"{k}[4]/D")
    meta = [ROOT.TNamed("generator", args.generator), ROOT.TNamed("conserve", args.conserve),
            ROOT.TNamed("fraction_missing", repr(args.fraction_missing))]

    scale = None  # StdHepP4 unit / GeV, fixed (and checked) at the first swapped event
    m_e = None
    n_tot = tin.GetEntries() if args.max_events < 0 else min(args.max_events, tin.GetEntries())
    counts = {"swapped": 0, "not_muon": 0, "no_lepton": 0, "unbalanced": 0, "code_not_updated": 0}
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

        nu, lep = find_primary_lepton(n, pdg, status, fm, gen["use_mother"])
        if lep < 0:
            counts["no_lepton"] += 1
        else:
            b_i["lep_index"][0] = lep
            b_i["nu_pdg_orig"][0] = pdg[nu]
            b_i["lep_pdg_orig"][0] = pdg[lep]
        if lep >= 0 and int(pdg[lep]) in LEP_SWAP and int(pdg[nu]) in NU_SWAP:
            old = p4[lep].copy()
            if scale is None:
                scale = unit_scale_from_muon(old)
                if scale is None or (gen["scale"] is not None and scale != gen["scale"]):
                    sys.exit(f"ERROR: entry {ient}: muon invariant mass {invariant_mass(old)} does not match "
                             f"{args.generator} StdHepP4 units ({M_MU} GeV" + (" or MeV)" if gen["scale"] is None else ")"))
                m_e = M_E * scale
                print(f"StdHepP4 unit: {'GeV' if scale == 1. else 'MeV'}")
            new = swapped_lepton_p4(old, args.conserve, m_e)
            d = old - new  # what the hadronic side must absorb
            p4[lep] = new
            pdg[lep] = LEP_SWAP[int(pdg[lep])]
            nu_old = int(pdg[nu])
            pdg[nu] = NU_SWAP[nu_old]

            # fraction_missing (== 1 for now) of d goes to the nuclear remnant
            rem = -1
            if gen["remnant_status"] is not None:
                rem = next((i for i in range(n) if status[i] == gen["remnant_status"]), -1)
            if rem >= 0:
                p4[rem] += args.fraction_missing * d
            else:
                counts["unbalanced"] += 1
                b_i["unbalanced"][0] = 1

            if update_code:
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
    for obj in meta:
        obj.Write()
    fout.Close()
    fin.Close()

    print(f"processed {n_tot} events from {args.infile} ({args.generator}, tree {gen['tree']}), "
          f"conserve {args.conserve}, fraction_missing {args.fraction_missing}")
    print(f"  swapped mu -> e:             {counts['swapped']}")
    print(f"  unchanged (lepton not mu):   {counts['not_muon']}")
    print(f"  unchanged (no lepton found): {counts['no_lepton']}")
    if gen["remnant_status"] is None:
        print(f"  {args.generator} records have no remnant entry: d stored only in {args.info_tree} "
              f"({counts['unbalanced']} events flagged unbalanced)")
    elif counts["unbalanced"]:
        print(f"  WARNING: {counts['unbalanced']} swapped events have no remnant (status {gen['remnant_status']}): "
              f"left unbalanced (flag 'unbalanced' in {args.info_tree})")
    if counts["code_not_updated"]:
        print(f"  WARNING: {counts['code_not_updated']} swapped events with no 'nu:+-14;' in EvtCode (not updated)")
    print(f"saved {args.outfile}")


if __name__ == "__main__":
    sys.exit(main())
