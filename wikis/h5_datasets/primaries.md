# `primaries`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** all GENIE **final-state** particles of the interaction (StdHep status == 1), **including the lepton**.
**Rows:** one per particle; `Genie_nParts` rows per event.
**True / reco:** **all true** (generator level, before Geant4).

## Source
`Edepsim_ana.py` reads the GENIE `gRooTracker` tree (`input_file.gtrac.root`). It keeps every particle with `StdHepStatus == 1`, stores `StdHepP4 × 1000` (GeV → MeV), and writes the branches `GenieParts_pdg` and `GenieParts_p{0..3}_MeV`.

| Column | Type | Unit | Meaning |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `pdg` | **u4** | – | PDG code. ⚠ Negative codes wrap around (e.g. π⁻ −211 → 4294967085); use `.astype(np.int32)`. Nuclear remnants appear as 10-digit codes (`100ZZZAAAI`) |
| `p0_MeV` | f4 | MeV | **px** |
| `p1_MeV` | f4 | MeV | **py** |
| `p2_MeV` | f4 | MeV | **pz** |
| `p3_MeV` | f4 | MeV | **E** (total energy) |

## Notes
- The frame is the original GENIE / ND beam frame. The momenta are **not rotated** to the ND or FD throw; the throws rotate only the deposits. To get hadron kinematics consistent with `segments`, you would have to apply the same rotations yourself; they are not saved.
- For hadron kinematics: select rows whose `pdg` (as int32) is not a lepton (|pdg| ∉ 11..16). KE = `p3 − m`, with m = √(E² − p²).
- There is also a per-particle CAF view, [`nd_paramreco_part`](nd_paramreco_part.md). It holds the same particles but in GeV, with track variables from the ND-geometry edep-sim run.
