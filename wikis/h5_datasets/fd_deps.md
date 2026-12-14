# `fd_deps`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** the same energy deposits as [`segments`](segments.md), placed at the **FD throw position**. Stage 3A turns these into FD SimChannels.
**Rows:** one per deposit; `nEdeps` rows per event, the same count as `segments`.
**True / reco:** **all true** (Geant4 deposits plus a geometric transformation).

## Where it comes from
`Edepsim_ana.py` (untrimmed pass) does: ND-thrown deposits → `move2ndorigin` → `getn2fEarthCurvatureCorr` → translation to the FD vertex (`getFDContainment4RandomThrow`). The writer reads `fd_deps_{start,stop}_{x,y,z}_cm_pair_nd_nonecc`, `deps_{start,stop}_t_us` and `deps_E_MeV`.

## Columns

| Column | Type | Unit | Meaning / source |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `uniqID` | u4 | – | deposit index in the event (0..nEdeps−1). It is the **same deposit** as the `segments` row with the same (`eventID`, `uniqID`) |
| `x_start`, `y_start`, `z_start` | f4 | cm | start point, FD frame |
| `x_end`, `y_end`, `z_end` | f4 | cm | end point, FD frame |
| `x`, `y`, `z` | f4 | cm | midpoint |
| `t0_start`, `t0_end`, `t0` | **f8** | µs | edep-sim times (start, stop, mean); not changed by the throw |
| `dE` | f4 | MeV | deposited energy (identical to `segments.dE`) |
| `dx` | f4 | cm | segment length |
| `dEdx` | f4 | MeV/cm | `dE/dx` |
| `outsideNDLAr` | i4 | – | ⚠ always −1 (placeholder, never computed) |

## Notes
- Note that `fd_deps` has no `trackID` and no `pdgID`. To get them, join to `segments` on (`eventID`, `uniqID`). `trackID` is reliable there; `pdgID` is not.
- `segments` stores times as f4 and `fd_deps` as f8. The values are the same.
