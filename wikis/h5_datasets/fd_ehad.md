# `fd_ehad` and `fd_ehad_trim`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** hadronic energy accounting of the event at the **FD throw position**.
- `fd_ehad` comes from the untrimmed pass.
- `fd_ehad_trim` comes from the `--trim` pass (see [`fd_deps_trim`](fd_deps_trim.md)).

**Rows:** one per event, in each dataset.
**True / reco:** **all true** (sums of true Geant4 deposits). There is no FD reco here; the FD reco is added in stage 3 (`fd_reco`, `fd_reco_trim`).

## How it is computed (`Edepsim_ana.py`, after a passing FD throw)
The code loops over all deposits and keeps only **hadronic** ones (not from the primary lepton or its descendants). The containment tests use the deposit **start** point in the FD frame against `FDActiveVol_min/max`.

| Column | Type | Unit | Meaning |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `fd_true_had_edep` | f4 | GeV | Σ hadronic deposit energy, anywhere (`FD_TrueHadEdep × 0.001`) |
| `fd_true_had_cont_edep` | f4 | GeV | Σ hadronic energy whose start point is inside the FD active volume (`FD_TrueHadContEdep`) |
| `fd_true_had_out_edep` | f4 | GeV | Σ hadronic energy outside it (`FD_TrueHadOutEdep`). `cont + out = edep` |
| `fd_true_had_act_edep` | f4 | GeV | Σ inside the active volume (`FD_TrueHadActEdep`). ⚠ It uses the **same box** as `cont`, so it is identical to `fd_true_had_cont_edep` |
| `fd_true_had_edep_collar` | f4 | GeV | Σ active-volume hadronic energy within 30 cm of any face (`FD_TrueHadEdepCollar`): the veto collar |
| `hadTrue` | f4 | GeV | copied from the **ND CAF** (`caf.hadTrue`), the same value as in [`nd_ehad`](nd_ehad.md). It is not an FD quantity; see below |

## `hadTrue` (from `dumpTree_tdr_nogeoeff_larbath.py`, ×0.001 in `makeCAF`)
`hadTrue` is the true hadronic **available energy** from the generator final state:
- **E** for hadrons other than p and n;
- **E − m** (kinetic energy) for p and n;
- the remnant-nucleus recoil KE.

⚠ The nucleus branch uses `=` instead of `+=` and overwrites the sum (see the overview).

## Notes
- The trim pass's `fd_true_had_*` values are computed with the trimmed deposit list, so `fd_ehad_trim.fd_true_had_edep ≤ fd_ehad.fd_true_had_edep`. See the caveats in [`fd_deps_trim`](fd_deps_trim.md) (same transform as the untrimmed pass while the ND throw is fixed).
- If the trim pass failed its throws, `fd_ehad_trim` still gets a row, but with 0 values (the per-event defaults).
