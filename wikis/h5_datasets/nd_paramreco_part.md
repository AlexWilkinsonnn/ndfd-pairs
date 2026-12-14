# `nd_paramreco_part`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** per-particle arrays of the ND CAF (`fs*`), one row per generator final-state particle.
**Rows:** `nd_paramreco.nFSP` rows per event (present when `--param_reco_file` is given).
**True / reco:** ⚠ **all true, despite the `Reco` prefix.**
- The 4-momenta are the true generator momenta.
- The track variables are computed from true Geant4 deposits in the ND-geometry edep-sim run.
- No smearing is applied anywhere.

⚠ Like [`nd_paramreco`](nd_paramreco.md), this describes the event at the **original GENIE vertex in the ND geometry**, not the thrown event in [`segments`](segments.md).

## Source
- `dumpTree_tdr_nogeoeff_larbath.py` loops over the edep-sim primaries (`fsPdg`, `fsPx/Py/Pz`, `fsE`, MeV). It accumulates per-primary hit info from the hits in **live LAr only** (`hitsAct`, `volLArActive`) whose trajectory is the primary itself (`ParentId == -1`). So track length and calorimetry stop at the ND-LAr active boundary and at internal dead regions.
- `makeCAF.cxx` copies the result with ×0.001 for energies.
- The writer maps `fs*` → `Reco*`.

| Column | Type | Unit | Meaning |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `partID` | u4 | – | particle index in the event (0..nFSP−1) |
| `RecoPdg` | i4 | – | `fsPdg`: true PDG (signed; the type here is i4, so no wrap) |
| `RecoE` | f4 | GeV | `fsE`: true total energy |
| `RecoPx`, `RecoPy`, `RecoPz` | f4 | GeV | `fsPx/Py/Pz`: true momentum, GENIE frame |
| `RecoTrkLen` | f4 | cm | `fsTrkLen`: summed length of the primary's own Geant4 steps (excludes daughters) |
| `RecoTrkFrontdEdX` | f4 | GeV/cm **(unverified unit)** | `fsTrkFrontdEdX × 0.001`: dE/dx near the track start |
| `RecoTrkEnddEdX` | f4 | GeV/cm **(unverified unit)** | `fsTrkEnddEdX × 0.001`: dE/dx near the track end |
| `RecoTrkEndpointBall` | f4 | GeV | `fsTrkEndpointBall × 0.001`: energy deposited within 10 mm of the track endpoints (`int_energy` in dumpTree) **(unverified:** exactly which endpoint) |
| `RecoTrkCalo` | f4 | GeV | `fsTrkCalo × 0.001`: summed deposited energy of the primary's own steps |

## Notes
- **For hadron kinematics,** this table is equivalent to [`primaries`](primaries.md) but in GeV, with signed PDG codes and extra track info. `makeCAF` uses `RecoTrkLen` of μ/π to choose the "longest MIP" for the parameterised muon/NC decision.
- Only the primary's **own** steps count toward the track variables. The energy of secondaries (e.g. a π⁰'s photons) is not in `RecoTrkCalo`.
