#!/usr/bin/env python
"""
Inspect ND-FD pair HDF5 files (output of ndfd_depos stage, and later stages).

Usage:
  python inspect_ndfd_h5.py FILE.h5 [FILE2.h5 ...]          # summary of every file
  python inspect_ndfd_h5.py FILE.h5 --events                # + per-event table
  python inspect_ndfd_h5.py FILE.h5 --event 3               # detail of one eventID
  python inspect_ndfd_h5.py FILE.h5 --event 3 --plot ev3.png  # + ND/FD deposit display (needs matplotlib),
                                                              # vertex (vertices / fd_vertices) as a red star
  python inspect_ndfd_h5.py FILE.h5 --event 3 -i          # same display in an interactive window (zoom, pan);
                                                          # needs a display (ssh -Y on the gpvm); --plot also saves it
  python inspect_ndfd_h5.py FILE.h5 --lepton_swap [--event 3 --plot ev3.png]  # + mu -> e swapped events

Every run also saves energy distributions over ALL given files (default ndfd_dists.png,
change with --dists OUT.png, skip with --no-dists):
  - total deposited energy per event: ND (segments), FD (fd_deps), FD trimmed (fd_deps_trim)
  - hadronic deposited energy per event: nd_ehad, fd_ehad, fd_ehad_trim (+ true hadronic energy)
  - FD/ND ratio of hadronic deposited energy, and energy fraction removed by the FD trim
  - per-event hadronic deposited energy, FD (fd_ehad, fd_ehad_trim) vs ND (nd_ehad)
  - true and ND-reco neutrino energy
Note: the files have no trimmed ND quantities, only FD ones.

--lepton_swap: also use fd_deps_electron (FD deposits of the lepton-swapped run, same eventIDs
as fd_deps: mu -> e swapped when the primary lepton is a muon, the same event unchanged otherwise, e.g. NC;
same FD vertex position and orientation as the fd_deps event):
  - summary: electron-file events and their deposits, next to the ND (segments) and FD muon (fd_deps) ones
  - --event --plot: the fd_deps_electron deposits in an extra column of the event display
  - electron distributions over ALL given files in a separate file (default ndfd_dists_electron.png,
    change with --dists_electron OUT.png; skipped with --no-dists): total deposited energy and deposits
    per event (fd_deps_electron, FD muon, ND), fd_deps_electron / fd_deps ratio and scatter, split into
    swapped and unchanged events

Needs numpy + h5py; matplotlib for plots (all in the stage-1 venv, see bash/setup_ndfd.sh).
"""
import argparse
import sys

import h5py
import numpy as np

# Datasets keyed per deposit/particle (many rows per event) vs one row per event
PER_EVENT = ["vertices", "fd_vertices", "lepton", "nd_ehad", "fd_ehad", "fd_ehad_trim",
             "nd_paramreco", "fd_reco", "fd_reco_trim", "lepton_electron", "fd_ehad_electron"]
NUPDG = {14: "numu", -14: "numubar", 12: "nue", -12: "nuebar", 16: "nutau", -16: "nutaubar"}
ELE = "fd_deps_electron"  # lepton-swapped FD deposits (same FD throw as fd_deps), see --lepton_swap


def swapped_ids(f):
    """eventIDs whose primary lepton (lepton dataset) is a muon, i.e. mu -> e swapped in fd_deps_electron."""
    if "lepton" not in f or not f["lepton"].shape[0]:
        return set()
    lep = f["lepton"][()]
    # pdg is stored as u4 by the writer -> reinterpret as signed
    return set(lep["eventID"][np.abs(lep["pdg"].astype(np.uint32).view(np.int32)) == 13])


def dep_sums(f, name):
    """{eventID: (number of deposits, sum dE [MeV])} of a deposit dataset ({} if missing/empty)."""
    if name not in f or not f[name].shape[0]:
        return {}
    d = f[name][()]
    ids, inv, counts = np.unique(d["eventID"], return_inverse=True, return_counts=True)
    return dict(zip(ids, zip(counts, np.bincount(inv, weights=d["dE"]))))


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


def summary(f, lepton_swap=False):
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
    if lepton_swap:
        summary_electron(f)


def summary_electron(f):
    """fd_deps_electron events next to the ND and FD muon ones, swapped and unchanged events separately."""
    print(f"\nLepton swap ({ELE}, same FD throw as fd_deps):")
    if ELE not in f:
        print(f"  no {ELE} dataset in this file (not made with the lepswap produce script?)")
        return
    ele = dep_sums(f, ELE)
    fd = dep_sums(f, "fd_deps")
    sw = swapped_ids(f)
    print(f"  events: {ELE} {len(ele)}, fd_deps {len(fd)}, matching eventIDs {len(set(ele) & set(fd))};"
          f"  swapped mu -> e {len(set(ele) & sw)}, unchanged {len(set(ele) - sw)}")
    for sel_lab, ids in [("swapped", sorted(set(ele) & sw)), ("unchanged", sorted(set(ele) - sw))]:
        if not ids:
            continue
        print(f"  {sel_lab} events ({len(ids)}):")
        for name, lab in [("segments", "ND"), ("fd_deps", "FD"), (ELE, "FD electron file")]:
            s = dep_sums(f, name)
            if not s:
                continue
            n = np.array([s.get(i, (0, 0.0))[0] for i in ids])
            e = np.array([s.get(i, (0, 0.0))[1] for i in ids])
            print(f"    {lab:<17s} {name:<17s}: deps/event mean {n.mean():8.0f};  sum dE/event mean {e.mean():8.1f} MeV")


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


def event_detail(f, ev, plot=None, lepton_swap=False, interactive=False):
    print(f"\n=== eventID {ev} ===")
    for k in f.keys():
        ds = f[k]
        if not (isinstance(ds, h5py.Dataset) and ds.dtype.names and "eventID" in ds.dtype.names):
            continue
        rows = ds[()][ds["eventID"] == ev]
        if k in PER_EVENT or k in ("primaries", "primaries_electron", "nd_paramreco_part"):
            print(f"\n[{k}] ({len(rows)} rows)")
            for r in rows:
                # pdg columns are stored as u4 by the writer -> reinterpret as signed
                fmt = lambda n: (f"{n}={r[n]:.4g}" if np.issubdtype(type(r[n]), np.floating)
                                 else f"{n}={np.int32(np.uint32(r[n])) if 'pdg' in n.lower() else r[n]}")
                print("  " + ", ".join(fmt(n) for n in rows.dtype.names if n != "eventID"))
        else:
            print(f"\n[{k}] {len(rows)} deposits, sum dE = {rows['dE'].sum():.1f} MeV")
    if plot or interactive:
        try:
            import matplotlib
        except ImportError:
            print("\n--plot/-i need matplotlib (pip install matplotlib in the venv, or copy the file locally)")
            return
        if not interactive:
            matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        panels = [k for k in ("segments", "fd_deps", "fd_deps_trim") if k in f]
        if lepton_swap:
            if ELE in f and np.any(f[ELE]["eventID"] == ev):
                # fd_deps as third column, next to fd_deps_electron
                panels = [k for k in ("segments", "fd_deps_trim", "fd_deps") if k in f] + [ELE]
            else:
                print(f"\n--lepton_swap: no {ELE} deposits for eventID {ev} (no {ELE} in this file?)")
        fig, axes = plt.subplots(2, len(panels), figsize=(5 * len(panels), 8), squeeze=False)
        # interaction vertex, same frame and units (cm) as the deposits: ND (segments) from vertices,
        # FD (fd_deps, fd_deps_trim, fd_deps_electron) from fd_vertices
        vtx = {}
        for name, lab in [("vertices", "ND"), ("fd_vertices", "FD")]:
            if name in f:
                r = f[name][()]
                r = r[r["eventID"] == ev]
                if len(r):
                    vtx[lab] = r[0]
        data = {}
        for j, k in enumerate(panels):
            d = f[k][()]
            d = d[d["eventID"] == ev]
            data[k] = d
            v = vtx.get("ND" if k == "segments" else "FD")
            for i, (a, b) in enumerate([("z", "x"), ("z", "y")]):
                ax = axes[i, j]
                sc = ax.scatter(d[a], d[b], c=d["dE"], s=1, cmap="viridis")
                if v is not None:
                    ax.scatter(v[f"{a}_vert"], v[f"{b}_vert"], marker="*", s=150, c="red", edgecolors="k",
                               linewidths=0.6, zorder=3, label="vertex")
                    ax.legend(fontsize=7, loc="best")
                ax.set_xlabel(f"{a} [cm]"); ax.set_ylabel(f"{b} [cm]")
                ax.set_title(f"{k} ({b} vs {a})" + ("" if k != ELE else ", "
                             + ("mu -> e swapped" if ev in swapped_ids(f) else "unchanged")))
                fig.colorbar(sc, ax=ax, label="dE [MeV]")
        # fd_deps and fd_deps_electron: same x, y and z ranges (same FD frame), to compare them directly
        same = [k for k in ("fd_deps", ELE) if k in panels and len(data[k])]
        if len(same) == 2:
            lims = {}
            for c in "xyz":
                lo = min(data[k][c].min() for k in same); hi = max(data[k][c].max() for k in same)
                pad = 0.05 * (hi - lo) or 1.0
                lims[c] = (lo - pad, hi + pad)
            for k in same:
                for i, (a, b) in enumerate([("z", "x"), ("z", "y")]):
                    axes[i, panels.index(k)].set_xlim(lims[a])
                    axes[i, panels.index(k)].set_ylim(lims[b])
        fig.tight_layout()
        if plot:
            fig.savefig(plot, dpi=120)
            print(f"\nSaved event display to {plot}")
        if interactive:
            if matplotlib.get_backend().lower() in ("agg", "pdf", "svg", "ps", "cairo", "template"):
                print(f"\n-i: no interactive matplotlib backend ({matplotlib.get_backend()}): no display? "
                      "Use ssh -Y (X forwarding), or --plot to save a png")
            else:
                print("\n-i: showing the event display, close the window to continue")
                plt.show()
        plt.close(fig)


def collect_dists(f, acc):
    """Append per-event energies [GeV] from one file to acc (dict of lists)."""
    def sum_per_event(name):
        if name not in f or not f[name].shape[0]:
            return None
        d = f[name][()]
        ids, inv = np.unique(d["eventID"], return_inverse=True)
        return dict(zip(ids, np.bincount(inv, weights=d["dE"]) / 1e3))  # MeV -> GeV
    deps = {k: sum_per_event(k) for k in ("segments", "fd_deps", "fd_deps_trim")}
    ids = np.unique(f["vertices"]["eventID"]) if "vertices" in f else []
    for k, v in deps.items():
        if v is not None:
            acc.setdefault("dep_" + k, []).extend(v.get(i, 0.0) for i in ids)
    for name, col in (("nd_ehad", "nd_true_had_edep"), ("fd_ehad", "fd_true_had_edep"),
                      ("fd_ehad_trim", "fd_true_had_edep")):
        if name in f and f[name].shape[0]:
            e = np.sort(f[name][()], order="eventID")
            acc.setdefault("had_" + name, []).extend(e[col])
            if name == "nd_ehad":
                acc.setdefault("hadTrue", []).extend(e["hadTrue"])
    if "nd_paramreco" in f and f["nd_paramreco"].shape[0]:
        pr = f["nd_paramreco"][()]
        acc.setdefault("Ev", []).extend(pr["Ev"])
        acc.setdefault("Ev_reco", []).extend(pr["Ev_reco"])


def plot_dists(acc, out, nfiles):
    try:
        import matplotlib
    except ImportError:
        print("\nDistributions need matplotlib (use the venv from bash/setup_ndfd.sh); skipped")
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    a = {k: np.asarray(v, dtype=float) for k, v in acc.items()}
    nev = max((len(v) for v in a.values()), default=0)
    if not nev:
        print("\nNo events: no distributions plotted")
        return
    fig, ax = plt.subplots(2, 3, figsize=(16, 9))

    def hists(axis, items, title, xlabel, logy=False):
        present = [(a[k], lab) for k, lab in items if k in a and len(a[k])]
        if not present:
            axis.set_visible(False)
            return
        hi = max(np.percentile(v, 99.5) for v, _ in present) * 1.05 or 1.0
        bins = np.linspace(0, hi, 40)
        for v, lab in present:
            axis.hist(np.clip(v, 0, hi), bins=bins, histtype="step", lw=1.5,
                      label=f"{lab} (mean {v.mean():.3g})")
        axis.set_title(title); axis.set_xlabel(xlabel); axis.set_ylabel("events"); axis.legend(fontsize=8)
        if logy:
            axis.set_yscale("log")

    hists(ax[0, 0], [("dep_segments", "ND (segments)"), ("dep_fd_deps", "FD (fd_deps)"),
                     ("dep_fd_deps_trim", "FD trim (fd_deps_trim)")],
          "Total deposited energy per event", "E_dep [GeV]")
    hists(ax[0, 1], [("had_nd_ehad", "ND (nd_ehad)"), ("had_fd_ehad", "FD (fd_ehad)"),
                     ("had_fd_ehad_trim", "FD trim (fd_ehad_trim)"), ("hadTrue", "true hadronic E")],
          "Hadronic deposited energy per event", "E_had [GeV]")

    axr = ax[0, 2]
    if "had_nd_ehad" in a and "had_fd_ehad" in a and len(a["had_nd_ehad"]) == len(a["had_fd_ehad"]):
        nd = a["had_nd_ehad"]; ok = nd > 0
        bins = np.linspace(0, 2, 41)
        for k, lab in (("had_fd_ehad", "FD / ND"), ("had_fd_ehad_trim", "FD trim / ND")):
            if k in a and len(a[k]) == len(nd):
                axr.hist(np.clip(a[k][ok] / nd[ok], 0, 2), bins=bins, histtype="step", lw=1.5, label=lab)
        axr.set_title("Hadronic E_dep ratio (FD / ND)"); axr.set_xlabel("ratio"); axr.set_ylabel("events")
        axr.legend(fontsize=8)
    else:
        axr.set_visible(False)

    axt = ax[1, 0]
    if "dep_fd_deps" in a and "dep_fd_deps_trim" in a:
        full = a["dep_fd_deps"]; ok = full > 0
        frac = 1 - a["dep_fd_deps_trim"][ok] / full[ok]
        axt.hist(frac, bins=np.linspace(0, max(frac.max(), 1e-3) * 1.05, 40), histtype="step", lw=1.5)
        axt.set_title(f"FD energy removed by trim (mean {frac.mean():.3g})")
        axt.set_xlabel("1 - E_dep(trim) / E_dep(FD)"); axt.set_ylabel("events"); axt.set_yscale("log")
    else:
        axt.set_visible(False)

    hists(ax[1, 1], [("Ev", "true E_nu"), ("Ev_reco", "ND reco E_nu")], "Neutrino energy", "E_nu [GeV]")

    axs = ax[1, 2]
    nd = a.get("had_nd_ehad")
    fds = [(k, lab) for k, lab in (("had_fd_ehad", "FD (fd_ehad)"), ("had_fd_ehad_trim", "FD trim (fd_ehad_trim)"))
           if nd is not None and len(nd) and k in a and len(a[k]) == len(nd)]
    if fds:
        for k, lab in fds:
            axs.scatter(nd, a[k], s=6, label=lab)
        m = max([nd.max()] + [a[k].max() for k, _ in fds])
        axs.plot([0, m], [0, m], "k--", lw=0.8)
        axs.set_title("Per-event hadronic E_dep, FD vs ND"); axs.set_xlabel("ND E_had (nd_ehad) [GeV]")
        axs.set_ylabel("FD E_had [GeV]"); axs.legend(fontsize=8)
    else:
        axs.set_visible(False)

    fig.suptitle(f"{nev} events from {nfiles} file(s)")
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    print(f"\nSaved energy distributions to {out}")


def collect_dists_electron(f, acc):
    """Append per-event quantities of the fd_deps_electron events to acc (+ swapped flag)."""
    ele = dep_sums(f, ELE)
    if not ele:
        return
    ids = sorted(ele)
    sw = swapped_ids(f)
    acc.setdefault("swapped", []).extend(i in sw for i in ids)
    for name in ("segments", "fd_deps", ELE):
        s = dep_sums(f, name)
        if s:
            acc.setdefault("dep_" + name, []).extend(s.get(i, (0, 0.0))[1] / 1e3 for i in ids)  # MeV -> GeV
            acc.setdefault("n_" + name, []).extend(s.get(i, (0, 0.0))[0] for i in ids)


def plot_dists_electron(acc, out, nfiles):
    try:
        import matplotlib
    except ImportError:
        print("\nElectron distributions need matplotlib (use the venv from bash/setup_ndfd.sh); skipped")
        return
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    a = {k: np.asarray(v, dtype=float) for k, v in acc.items()}
    if not len(a.get("dep_" + ELE, [])):
        print(f"\nNo {ELE} events: no electron distributions plotted")
        return
    nev = len(a["dep_" + ELE])
    sw = a["swapped"].astype(bool)
    items = [("segments", "ND (segments)"), ("fd_deps", "FD (fd_deps)"), (ELE, f"FD electron file ({ELE})")]
    fig, ax = plt.subplots(2, 2, figsize=(12, 9))

    def hists(axis, prefix, title, xlabel):
        present = [(a[prefix + k], lab) for k, lab in items if prefix + k in a]
        hi = max(np.percentile(v, 99.5) for v, _ in present) * 1.05 or 1.0
        bins = np.linspace(0, hi, 40)
        for v, lab in present:
            axis.hist(np.clip(v, 0, hi), bins=bins, histtype="step", lw=1.5, label=f"{lab} (mean {v.mean():.3g})")
        axis.set_title(title); axis.set_xlabel(xlabel); axis.set_ylabel("events"); axis.legend(fontsize=8)

    hists(ax[0, 0], "dep_", "Total deposited energy per event", "E_dep [GeV]")
    hists(ax[0, 1], "n_", "Deposits per event", "number of deposits")

    if "dep_fd_deps" in a:
        e, mu = a["dep_" + ELE], a["dep_fd_deps"]
        for sel, lab in ((sw, "swapped mu -> e"), (~sw, "unchanged")):
            ok = sel & (mu > 0)
            if not ok.any():
                continue
            r = e[ok] / mu[ok]
            ax[1, 0].hist(np.clip(r, 0, 2), bins=np.linspace(0, 2, 41), histtype="step", lw=1.5,
                          label=f"{lab}: {ok.sum()} events (mean {r.mean():.3g})")
            ax[1, 1].scatter(mu[sel], e[sel], s=6, label=lab)
        ax[1, 0].set_title(f"E_dep {ELE} / fd_deps")
        ax[1, 0].set_xlabel("ratio"); ax[1, 0].set_ylabel("events"); ax[1, 0].legend(fontsize=8)
        m = max(mu.max(), e.max())
        ax[1, 1].plot([0, m], [0, m], "k--", lw=0.8)
        ax[1, 1].set_title(f"Per-event total E_dep, {ELE} vs fd_deps")
        ax[1, 1].set_xlabel("FD E_dep (fd_deps) [GeV]"); ax[1, 1].set_ylabel(f"E_dep ({ELE}) [GeV]")
        ax[1, 1].legend(fontsize=8)
    else:
        ax[1, 0].set_visible(False); ax[1, 1].set_visible(False)

    fig.suptitle(f"{ELE}: {nev} events ({sw.sum()} swapped mu -> e, {(~sw).sum()} unchanged) from {nfiles} file(s)")
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    print(f"\nSaved electron distributions to {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--events", action="store_true", help="print one line per event")
    ap.add_argument("--event", type=int, help="print everything for this eventID")
    ap.add_argument("--plot", help="with --event: save ND/FD deposit display to this png")
    ap.add_argument("-i", "--interactive", action="store_true",
                    help="with --event: open the ND/FD deposit display in an interactive window")
    ap.add_argument("--dists", default="ndfd_dists.png", help="energy distributions png (default %(default)s)")
    ap.add_argument("--no-dists", action="store_true", help="do not plot energy distributions")
    ap.add_argument("--lepton_swap", action="store_true",
                    help="also use fd_deps_electron (lepton-swapped events): summary, event display, distributions")
    ap.add_argument("--dists_electron", default="ndfd_dists_electron.png",
                    help="with --lepton_swap: electron distributions png (default %(default)s)")
    a = ap.parse_args()
    if a.interactive and a.event is None:
        ap.error("-i/--interactive needs --event")
    acc, acc_e = {}, {}
    for fn in a.files:
        print(f"\n######## {fn}")
        with h5py.File(fn, "r") as f:
            summary(f, a.lepton_swap)
            if a.events:
                event_table(f)
            if a.event is not None:
                event_detail(f, a.event, a.plot, a.lepton_swap, a.interactive)
            if not a.no_dists:
                collect_dists(f, acc)
                if a.lepton_swap:
                    collect_dists_electron(f, acc_e)
    if not a.no_dists:
        plot_dists(acc, a.dists, len(a.files))
        if a.lepton_swap:
            plot_dists_electron(acc_e, a.dists_electron, len(a.files))


if __name__ == "__main__":
    sys.exit(main())
