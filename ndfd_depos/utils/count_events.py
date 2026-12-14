#!/usr/bin/env python
"""
Event counts through the stage-1 chain (1A GENIE -> 1B edep-sim -> 1C CAF -> 1D throws -> 1E h5).
Read only. Called at the end of produce_edep-paramreco_larbath_transrots_tdr_lepswap.sh, for the job log;
it also works by hand on saved files. A missing file is reported as "missing", it does not stop the script.

Usage (files in this order):
  python count_events.py GHEP GTRAC GTRAC_SWAP EDEP_LARBATH EDEP_ND EDEP_LARBATH_SWAP CAF \\
                         N2FD N2FD_TRIM N2FD_ELECTRON H5
    GHEP               GENIE ghep (tree gtree)
    GTRAC, GTRAC_SWAP  GENIE rootracker, original and lepton-swapped (gRooTracker)
    EDEP_*             edep-sim outputs: LAr bath, ND, LAr bath swapped (EDepSimEvents)
    CAF                ND CAF (caf)
    N2FD*              Edepsim_ana.py outputs n2fd_paired_out.root: untrimmed, trim, electron (myEvents;
                       also the number of entries with nd_fd_throws_passed)
    H5                 pair h5: rows and distinct eventIDs per dataset

Needs ROOT (PyROOT), numpy and h5py: the job environment at the end of the produce script.
"""
import os
import sys

import h5py
import numpy as np
import ROOT

ROWS = [("1A GENIE (ghep)", "gtree", False),
        ("1A GENIE rootracker", "gRooTracker", False),
        ("1B lepton-swapped rootracker", "gRooTracker", False),
        ("1B edep-sim LAr bath", "EDepSimEvents", False),
        ("1B edep-sim ND", "EDepSimEvents", False),
        ("1B edep-sim LAr bath, swapped", "EDepSimEvents", False),
        ("1C CAF", "caf", False),
        ("1D throws, untrimmed", "myEvents", True),
        ("1D throws, trim", "myEvents", True),
        ("1D throws, swapped (electron)", "myEvents", True)]


def entries(path, tree, passed=False):
    """Number of entries of tree in path (plus how many passed the throws), or why not."""
    if not os.path.exists(path):
        return "missing"
    f = ROOT.TFile.Open(path)
    if not f or f.IsZombie():
        return "cannot open"
    t = f.Get(tree)
    if not t:
        f.Close()
        return "no {} tree".format(tree)
    n = t.GetEntries()
    if passed:
        n = "{} ({} passed throws)".format(n, t.GetEntries("nd_fd_throws_passed"))
    f.Close()
    return n


def main():
    args = sys.argv[1:]
    if len(args) != len(ROWS) + 1:
        print(__doc__)
        return 1
    for (label, tree, passed), path in zip(ROWS, args):
        print("  {:32s} {}".format(label, entries(path, tree, passed)))
    h5 = args[-1]
    if not os.path.exists(h5):
        print("  {:32s} missing".format("1E h5"))
        return 0
    with h5py.File(h5, "r") as f:
        for k in f:
            d = f[k]
            ev = len(np.unique(d["eventID"])) if d.dtype.names and "eventID" in d.dtype.names else "-"
            print("  {:32s} {} rows, {} events".format("1E h5 " + k, d.shape[0], ev))
    return 0


if __name__ == "__main__":
    sys.exit(main())
