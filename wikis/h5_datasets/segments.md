# `segments`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** energy deposits ("segments") of the LAr-bath edep-sim event, moved to the **ND throw position**. Rows have the format larnd-sim expects, which is why some columns are placeholders.
**Rows:** one per deposit; `nEdeps` rows per event (only events with ≥ 20 deposits are in the file).
**True / reco:** **all true.** These are Geant4 (edep-sim) steps that went through a geometric transformation; there is no detector simulation.

## Where it comes from
- **Deposits:** the LAr-bath edep-sim run (`edep_larbath`, step 1B), read by `Edepsim_ana.py` (step 1D). Every deposit in every `SegmentDetector` is kept; the untrimmed pass has no volume cut.
- **Transformation:** `Edepsim_ana.py` moves the event to the ND throw vertex, which is **always (0, 0, 0)** (see [`vertices`](vertices.md)). It rotates the event by the beam-direction change between the original and the new vertex. The φ rotation about the beam direction is fixed to 2π, i.e. none (`getNDContainment4RandomThrowX`). Start and stop points are transformed separately.
- **Writer:** `dumpTree_larndsimv0_3_4_transrots-paramreco.py`, from the branches `nd_deps_{start,stop}_{x,y,z}_cm_nonecc`, `deps_{start,stop}_t_us`, `deps_E_MeV` and `deps_trkID`.

## Columns

| Column | Type | Unit | Meaning / source |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index (see overview) |
| `trackID` | u4 | – | edep-sim trajectory ID of the deposit (`hitSegment.Contrib[0]`) |
| `uniqID` | u4 | – | index of the deposit within its event (0..nEdeps−1); the same deposit has the same `uniqID` in `fd_deps` |
| `pdgID` | i4 | – | ⚠ **never filled**: uninitialised memory. The PDG is in the throw tree (`deps_pdg`) but is not written |
| `x_start`, `y_start`, `z_start` | f4 | cm | deposit start point, ND throw frame (`nd_deps_start_*_cm_nonecc`) |
| `x_end`, `y_end`, `z_end` | f4 | cm | deposit end point (`nd_deps_stop_*_cm_nonecc`) |
| `x`, `y`, `z` | f4 | cm | midpoint (computed by the writer) |
| `t0_start`, `t0_end` | f4 | µs | edep-sim start/stop time (`deps_*_t_us`); **not** changed by the throw |
| `t0` | f4 | µs | mean of `t0_start` and `t0_end` |
| `t_start`, `t_end`, `t` | f4 | – | always 0 (larnd-sim placeholder) |
| `dE` | f4 | MeV | deposited energy (`deps_E_MeV`) |
| `dx` | f4 | cm | segment length \|end − start\| |
| `dEdx` | f4 | MeV/cm | `dE/dx` (0 if `dx` = 0) |
| `n_electrons`, `n_photons` | u4 | – | always 0 (larnd-sim fills these) |
| `tran_diff`, `long_diff` | f4 | – | always 0 (larnd-sim fills these) |
| `pixel_plane` | i4 | – | always 0 (larnd-sim fills this) |

## Notes
- The ND coordinate system is the one used by `Edepsim_ana.py` / geoEff, which includes the `NDLAr_OnAxis_offset`. The lepton NN and the FV checks subtract that offset; the stored positions are **not** offset-subtracted. **(unverified:** whether this matches the coordinate system larnd-sim expects; it does not matter for the TDR workflow.)
- Deposits can lie outside the ND-LAr active volume. Nothing is cut here. `Edepsim_ana.py` computes per-deposit in/out flags (`nd_deps_{start,stop}_InNDLAr_nonecc`), but the writer does not save them.
