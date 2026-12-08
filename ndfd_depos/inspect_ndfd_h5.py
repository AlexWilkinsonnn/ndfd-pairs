#!/usr/bin/env python
"""
Inspect ND-FD pair HDF5 files (output of ndfd_depos stage, and later stages).

Usage:
  python inspect_ndfd_h5.py FILE.h5 [FILE2.h5 ...]          # summary of every file
  python inspect_ndfd_h5.py FILE.h5 --events                # + per-event table
  python inspect_ndfd_h5.py FILE.h5 --event 3               # detail of one eventID
  python inspect_ndfd_h5.py FILE.h5 --event 3 --plot ev3.png  # + ND/FD deposit display (needs matplotlib)

Needs only numpy + h5py (e.g. the stage-1 venv .venv_3.9.2_ndfd_pairs).
"""
import argparse
import sys

import h5py
import numpy as np

# Datasets keyed per deposit/particle (many rows per event) vs one row per event
PER_EVENT = ["vertices", "fd_vertices", "lepton", "nd_ehad", "fd_ehad", "fd_ehad_trim",
             "nd_paramreco", "fd_reco", "fd_reco_trim"]
NUPDG = {14: "numu", -14: "numubar", 12: "nue", -12: "nuebar", 16: "nutau", -16: "nutaubar"}


def describe_dataset(name, obj):
    if isinstance(obj, h5py.Group):
        return f"  {name:<22s} group ({len(obj)} members)"
    ds = obj
    line = f"  {name:<22s} {str(ds.shape):<12s}"
    if ds.dtype.names and "eventID" in ds.dtype.names and ds.shape and ds.shape[0]:
        ev = ds["eventID"]
        line += f" {len(np.unique(ev)):4d} events  ({len(ds.dtype.names)} fields)"
    elif ds.dtype.names:
        line += f" ({len(ds.dtype.names)} fields)"
    return line


def summary(f):
    print("Datasets:")
    for k in f.keys():
        print(describe_dataset(k, f[k]))

    ids = {k: set(np.unique(f[k]["eventID"])) for k in f.keys()
           if isinstance(f[k], h5py.Dataset) and f[k].dtype.names and "eventID" in f[k].dtype.names}
    if ids:
        allids = set.union(*ids.values())
        missing = {k: len(allids - v) for k, v in ids.items() if allids - v}
        print(f"\nUnique eventIDs: {len(allids)}"
              + ("" if not missing else f"   (datasets missing some events: {missing})"))

    if "nd_paramreco" in f and f["nd_paramreco"].shape[0]:
        pr = f["nd_paramreco"][()]
        print("\nTruth (nd_paramreco):")
        flav = {NUPDG.get(p, str(p)): int(np.sum(pr["nuPDG"] == p)) for p in np.unique(pr["nuPDG"])}
        print(f"  flavours: {flav}   CC: {int(pr['isCC'].sum())}/{len(pr)}")
        for var, lab in [("Ev", "E_nu true [GeV]"), ("Ev_reco", "E_nu ND reco [GeV]"),
                         ("LepE", "E_lep true [GeV]"), ("Elep_reco", "E_lep ND reco [GeV]"),
                         ("ND_Ehad_reco", "E_had ND reco [GeV]")]:
            v = pr[var]
            print(f"  {lab:<22s} mean {v.mean():7.3f}  min {v.min():7.3f}  max {v.max():7.3f}")
        mc = int(pr["muon_contained"].sum()); mt = int(pr["muon_tracker"].sum())
        print(f"  muon contained: {mc}   tracker-matched: {mt}   other: {len(pr) - mc - mt}")

    for name, lab in [("nd_ehad", "nd"), ("fd_ehad", "fd")]:
        if name in f and f[name].shape[0]:
            e = f[name][()]
            cols = [c for c in e.dtype.names if c != "eventID"]
            print(f"\n{name} (means): " + ", ".join(f"{c}={e[c].mean():.3g}" for c in cols))

    for name in ["segments", "fd_deps", "fd_deps_trim"]:
        if name in f and f[name].shape[0]:
            d = f[name][()]
            _, counts = np.unique(d["eventID"], return_counts=True)
            sumE = np.bincount(np.searchsorted(np.unique(d["eventID"]), d["eventID"]), weights=d["dE"])
            print(f"{name:<13s}: deps/event mean {counts.mean():8.0f};  sum dE/event mean {sumE.mean():8.1f} MeV")


def event_table(f):
    pr = f["nd_paramreco"][()] if "nd_paramreco" in f else None
    seg = f["segments"]["eventID"] if "segments" in f else np.array([])
    fdd = f["fd_deps"]["eventID"] if "fd_deps" in f else np.array([])
    fdt = f["fd_deps_trim"]["eventID"] if "fd_deps_trim" in f else np.array([])
    ids = np.unique(f["vertices"]["eventID"])
    print(f"\n{'evID':>5} {'nu':>8} {'CC':>3} {'Ev':>7} {'Ev_reco':>7} {'Elep':>6} {'nND':>7} {'nFD':>7} {'nFDtrim':>7}"
          f" {'ND vtx (cm)':>24} {'FD vtx (cm)':>24}")
    v = {r["eventID"]: r for r in f["vertices"][()]}
    vf = {r["eventID"]: r for r in f["fd_vertices"][()]} if "fd_vertices" in f else {}
    prd = {r["eventID"]: r for r in pr} if pr is not None else {}
    for i in ids:
        p = prd.get(i)
        nu = NUPDG.get(int(p["nuPDG"]), "?") if p is not None else "-"
        cc = int(p["isCC"]) if p is not None else -1
        fmt_v = lambda r: "({:7.1f},{:7.1f},{:7.1f})".format(r["x_vert"], r["y_vert"], r["z_vert"]) if r is not None else "-"
        print(f"{i:5d} {nu:>8} {cc:3d} {p['Ev'] if p is not None else np.nan:7.3f} "
              f"{p['Ev_reco'] if p is not None else np.nan:7.3f} {p['LepE'] if p is not None else np.nan:6.2f} "
              f"{np.sum(seg == i):7d} {np.sum(fdd == i):7d} {np.sum(fdt == i):7d} "
              f"{fmt_v(v.get(i)):>24} {fmt_v(vf.get(i)):>24}")


def event_detail(f, ev, plot=None):
    print(f"\n=== eventID {ev} ===")
    for k in f.keys():
        ds = f[k]
        if not (isinstance(ds, h5py.Dataset) and ds.dtype.names and "eventID" in ds.dtype.names):
            continue
        rows = ds[()][ds["eventID"] == ev]
        if k in PER_EVENT or k in ("primaries", "nd_paramreco_part"):
            print(f"\n[{k}] ({len(rows)} rows)")
            for r in rows:
                # pdg columns are stored as u4 by the writer -> reinterpret as signed
                fmt = lambda n: (f"{n}={r[n]:.4g}" if np.issubdtype(type(r[n]), np.floating)
                                 else f"{n}={np.int32(np.uint32(r[n])) if 'pdg' in n.lower() else r[n]}")
                print("  " + ", ".join(fmt(n) for n in rows.dtype.names if n != "eventID"))
        else:
            print(f"\n[{k}] {len(rows)} deposits, sum dE = {rows['dE'].sum():.1f} MeV")
    if plot:
        try:
            import matplotlib
        except ImportError:
            print("\n--plot needs matplotlib (pip install matplotlib in the venv, or copy the file locally)")
            return
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        panels = [k for k in ("segments", "fd_deps", "fd_deps_trim") if k in f]
        fig, axes = plt.subplots(2, len(panels), figsize=(5 * len(panels), 8), squeeze=False)
        for j, k in enumerate(panels):
            d = f[k][()]
            d = d[d["eventID"] == ev]
            for i, (a, b) in enumerate([("z", "x"), ("z", "y")]):
                ax = axes[i, j]
                sc = ax.scatter(d[a], d[b], c=d["dE"], s=1, cmap="viridis")
                ax.set_xlabel(f"{a} [cm]"); ax.set_ylabel(f"{b} [cm]"); ax.set_title(f"{k} ({b} vs {a})")
                fig.colorbar(sc, ax=ax, label="dE [MeV]")
        fig.tight_layout()
        fig.savefig(plot, dpi=120)
        print(f"\nSaved event display to {plot}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--events", action="store_true", help="print one line per event")
    ap.add_argument("--event", type=int, help="print everything for this eventID")
    ap.add_argument("--plot", help="with --event: save ND/FD deposit display to this png")
    a = ap.parse_args()
    for fn in a.files:
        print(f"\n######## {fn}")
        with h5py.File(fn, "r") as f:
            summary(f)
            if a.events:
                event_table(f)
            if a.event is not None:
                event_detail(f, a.event, a.plot)


if __name__ == "__main__":
    sys.exit(main())
