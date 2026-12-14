# `lepton`

← [Stage 1 h5 overview](../STAGE1_H5.md)

**Content:**
- the GENIE final-state lepton;
- the ND muon-NN probabilities for the chosen ND throw;
- the lepton energy deposited outside ND-LAr.

**Rows:** one per event.
**True / reco:**
- the 4-momentum is **true**;
- the two NN probabilities are a **model estimate**: a neural net trained on full ND simulation to predict muon containment and tracker matching, not a reconstruction;
- the KE-outside value is **true** (a sum of Geant4 deposits).

| Column | Type | Unit | Meaning / source |
|---|---|---|---|
| `eventID` | u4 | – | throw-tree entry index |
| `pdg` | **u4** | – | `Genie_final_lep_pdg`. ⚠ This is the **last** status-1 GENIE particle with \|pdg\| in 11..16, so for **NC it is the outgoing neutrino**. Negative codes wrap (μ⁺ −13 → 4294967283); use `.astype(np.int32)` |
| `p0_MeV`, `p1_MeV`, `p2_MeV`, `p3_MeV` | f4 | MeV | lepton **px, py, pz, E** (GENIE `StdHepP4 × 1000`), in the original GENIE frame, **not** rotated to the throw |
| `nn_lep_contained_prob` | f4 | – | `nd_lep_contained_prob_nonecc` = softmax output [0] of `muonEffModel`, evaluated on the lepton momentum **rotated to the ND throw** plus the throw vertex (offset-subtracted) |
| `nn_lep_tracker_prob` | f4 | – | softmax output [1] of the same NN: probability that the muon is matched in the downstream tracker |
| `lep_ke_outside_ndlar_MeV` | f4 | MeV | `nd_lep_ke_MeV_exit_ndlar_nonecc` = Σ energy of the lepton's (and its descendants') deposits that land **outside** the ND-LAr active volume after the ND throw |

## Notes
- The event is only in the file if `contained_prob ≥ nd_contained_mu_cut` **or** `tracker_prob ≥ nd_tracker_mu_cut` (the cuts are set in `Edepsim_ana.py`). The NN is applied to every event, CC or NC, using whatever lepton edep-sim calls the primary lepton. With the tdr config both cuts are 0, so the NN selects nothing.
- ⚠ **Fixed ND vertex (read from the code, not yet checked on data).** The ND throw vertex is always (0, 0, 0) (see [`vertices`](vertices.md)), i.e. (0, −5.5, −411) cm after subtracting `NDLAr_OnAxis_offset`, upstream of ND-LAr. So:
  - `nn_lep_contained_prob` and `nn_lep_tracker_prob` are evaluated at that vertex, outside the ND fiducial volume the NN was meant for;
  - `lep_ke_outside_ndlar_MeV` counts a deposit as inside ND-LAr only if it lands 411–911 cm downstream of the vertex (`NDActiveVol` z = 0..500 cm, offset-subtracted), so it is close to the lepton's total deposited energy for most events.
- `lep_ke_outside_ndlar_MeV` is labelled "KE at point of exiting ND-LAr" in the code. It is really the sum of the lepton's deposited energy outside the active volume, i.e. energy deposited in the LAr bath beyond ND-LAr. It approximates the exiting KE for a muon.
- The true lepton kinematics also appear in the CAF: `nd_paramreco.LepMom*`, `LepE` (GeV, same GENIE truth); the reco versions are `Elep_reco` and `theta_reco`.
