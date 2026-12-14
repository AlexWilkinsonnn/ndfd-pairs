# `nd_ehad`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:** hadronic energy accounting in the **ND geometry**, copied from the CAF (step 1C).
**Rows:** one per event (only present when `--param_reco_file` is given, which the tdr script always does).
**True / reco:** **all true** (sums of true Geant4 deposits).

⚠ **Different event placement.** These numbers come from the edep-sim run in the full ND geometry (`edep_ND`), at the **original GENIE vertex**. They do **not** come from the thrown LAr-bath event in [`segments`](segments.md). The GENIE interaction is the same, but the showers are separate Geant4 runs.

## How it is computed (`dumpTree_tdr_nogeoeff_larbath.py`, then `makeCAF` ×0.001 → GeV)
- Only **hadronic** hits count: `hit.PrimaryId != lepton track`.
- Each hit is classified by its midpoint.

| Column | Type | Unit | Meaning |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index (= CAF entry) |
| `nd_true_had_edep` | f4 | GeV | `ND_TrueHadEdep`: hadronic deposits in **any** volume with a valid geometry node |
| `nd_true_had_cont_edep` | f4 | GeV | `ND_TrueHadContEdep`: hits whose midpoint is inside the `volArgonCubeActive` box (±357.35, −145.123..155.897, 411.45..920.55 cm). This includes dead regions inside ND-LAr |
| `nd_true_had_out_edep` | f4 | GeV | `ND_TrueHadOutEdep`: hits outside that box. `cont + out = edep` |
| `nd_true_had_act_edep` | f4 | GeV | `ND_TrueHadActEdep`: hits in `volLArActive` only (live LAr, no dead regions). This is also the ND "reco" hadronic energy (`ND_EhadReco`) |
| `hadTrue` | f4 | GeV | generator-level available hadronic energy (see [`fd_ehad`](fd_ehad.md#hadtrue-from-dumptree_tdr_nogeoeff_larbathpy-0001-in-makecaf)) |

## Notes
- `nd_true_had_act_edep` = `nd_paramreco.ND_Ehad_reco_nopile`. See [`nd_paramreco`](nd_paramreco.md).
